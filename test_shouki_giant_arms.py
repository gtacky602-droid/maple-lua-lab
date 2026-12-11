"""Check giant arms against combat windows, floor anchor, and raw/packed Luas."""
import argparse
import json
import math
from pathlib import Path
from hashlib import sha256
from PIL import Image, ImageDraw
from experience import LEVELS
from runtime import ROOT,native,runtime
from test_coop_local import expand_rectangles
from tools.staged_weekly_test_support import staged_runtime

def draw_preview(frame,arms):
    canvas=Image.new('RGB',(960,540),'#262038')
    ink=ImageDraw.Draw(canvas)
    ink.rectangle((0,480,960,540),fill='#4e4450')
    torso=Image.open(ROOT/'assets/shouki-weekly-robot-source-v1.png').convert('RGBA')
    for d in native(frame.draws):
        if d.get('source')!='shouki-weekly-robot-source-v1.png':continue
        x,y,w,h=d['box']
        piece=torso.crop((x,y,x+w,y+h))
        left=round(d['x']-d.get('anchorX',.5)*d['w']);top=round(d['y']-d['h'])
        rw,rh=round(d['x']+(1-d.get('anchorX',.5))*d['w'])-left,round(d['y'])-top
        if rw>0 and rh>0:
            piece=piece.resize((rw,rh),Image.Resampling.NEAREST)
            canvas.paste(piece,(left,top),piece)
    for arm in arms:
        for index in range(arm['firstDraw'],arm['lastDraw']+1):
            d=frame.draws[index]
            theta=d.rotation or 0
            co,si=math.cos(theta),math.sin(theta)
            hull=[(round(d.x+co*x-si*y),round(d.y+si*x+co*y)) for x,y in [(0,0),(d.w,0),(d.w,d.h),(0,d.h)]]
            ink.polygon(hull,fill=d.color)
    return canvas
def simulate(C,lua,move,staged,samples,preview=None, suppress_left=False):
    s=C.new(12);C.action(s,'story_start')
    C.grantExp(s,LEVELS[63]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'sumeru-hub');C.enterStoryNode(s,'shouki-godmaking-arena')
    w,spec=C.currentWeeklyBoss(s);a=s.actors[1];s.actors[2].hp=0
    a.x,a.y,a.ground,a.inv=300,480,True,0
    if suppress_left: w.suppressed.left=w.clock+1000
    w.index=list(spec.orders[1].values()).index(move)+1;w.rest=0
    C.step(s,1/60,lua.table())
    c=w.cast
    assert c.id==move
    report=[]
    for tick in samples:
        while c.t<tick:C.step(s,1/60,lua.table())
        f=C.frame(s,'sprite','legacy')
        arms=native(f.weeklyBoss.giantArms) or []
        if isinstance(arms,dict):arms=list(arms.values())
        assert len(set(p['side'] for p in arms))==len(arms)
        if preview is not None and (move,tick) in preview:
            canvas,xy=preview[(move,tick)]
            thumb=draw_preview(f,arms).resize((440,248),Image.Resampling.NEAREST)
            canvas.paste(thumb,xy)
            ImageDraw.Draw(canvas).text((xy[0]+8,xy[1]+8),f'{move} tick {tick}',fill='white',stroke_width=2,stroke_fill='black')
        item={'tick':tick,'hp':a.hp,'bossHP':w.primary.hp,'cast':c.id,'contacts':[],'arms':arms}
        for i,win in c.move.windows.items():
            if win[1]<=tick<win[2]:
                item['contacts'].append(i)
                if staged and suppress_left and i==1:
                    assert not [p for p in arms if p['index']==1]
                elif staged:
                    assert [p for p in arms if p['index']==i]
                    for p in [p for p in arms if p['index']==i]:
                        assert abs(p['y']+p['height']/2-spec.floorY+2)<.01
        if staged and tick in (90,120,168):
            for prof in ('h48c32','h32c16'):
                s.packRectArt=False;raw=C.frame(s,'rect',prof)
                draws=native(raw.draws)
                s.packRectArt=True;packed=C.frame(s,'rect',prof)
                packet={'draws':native(packed.draws),'rectBatches':native(packed.rectBatches)}
                expanded=list(expand_rectangles(packet))
                assert draws==expanded,(move,tick,prof,len(draws),len(expanded))
                item[prof]={'raw':len(draws),'packedCommands':len(packet['draws']),'expanded':len(expanded)}
            s.packRectArt=False
        report.append(item)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('patched',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    samples={'WN01':[30,72,90,101,115,127,148,168,179,201,216],'WN02':[30,56,72,77,88,112,120,125,145,155,168,173,190,205]}
    canvas=Image.new('RGB',(1320,496))
    preview={(move,t):(canvas,(x*440,y*248)) for y,(move,ts) in enumerate([('WN01',[72,90,115]),('WN02',[155,168,190])]) for x,t in enumerate(ts)}
    rows={}
    for label in ('web','baseline','nativeCandidate'):
        if label=='web':lua,C=runtime()
        else:
            ctx,lua=staged_runtime(args.baseline.resolve(),args.patched.resolve() if label=='nativeCandidate' else None,
                                  ('MapleArt023','MapleInit004','MapleLogic010'))
            C=ctx.C
        rows[label]={key:simulate(C,lua,key,label!='baseline',ts,preview if label=='web' else None) for key,ts in samples.items()}
        rows[label]['WN02-left-suppressed']=simulate(C,lua,'WN02',label!='baseline',[72,168],suppress_left=True)
    for move in rows['baseline']:
        for a,b,web in zip(rows['baseline'][move],rows['nativeCandidate'][move],rows['web'][move],strict=True):
            for k in ['tick','hp','bossHP','cast','contacts']:assert a[k]==b[k],(move,k,a,b)
            def joints(row):
                return [(q['side'],q['index'],q['x'],q['y'],q['width'],q['shoulderX'],q['shoulderY']) for q in row['arms']]
            assert joints(b)==joints(web),(move,b['tick'])
    rows['baselineGilSha256']=sha256(args.baseline.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    canvas.save(args.output.with_suffix('.png'))
