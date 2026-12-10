"""Compare close spinning and far forward WC04 in both directions through recovery."""
import argparse
import json
import tempfile
from hashlib import sha256
from pathlib import Path
from PIL import Image,ImageDraw
from runtime import native,runtime
from experience import LEVELS
from test_coop_local import expand_rectangles
from test_weekly_composed_tiles import instrument,pixels

def fight(C,lua,offset,ctx=None,canvas=None,column=0,compare_hazards=True):
    s=C.new(12);C.action(s,'story_start')
    C.grantExp(s,LEVELS[27]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor');C.enterStoryNode(s,'childe-golden-house-arena')
    w,spec=C.currentWeeklyBoss(s);a=s.actors[1];s.actors[2].hp=0
    a.x,a.y,a.ground,a.inv=w.primary.x+offset,480,True,0
    w.index=list(spec.orders[w.form].values()).index('WC04')+1;w.rest=0
    empty=lua.table();C.step(s,1/60,empty);c=w.cast
    assert c.id=='WC04' and bool(c.spin)==(abs(offset)<70)
    trace=sha256();minwidth=640;worst=[0,0];hp=[];web={}
    select=lua.eval("""function(f,hazards) local rest={};local tiles=0
      for _,d in ipairs(f.draws)do if d.source=='childe-idle-source-v1.png' then tiles=tiles+1
       elseif hazards or not (d.color=='#352942' or d.color=='#fa8d72' or d.color=='#ffe5ac' or d.color=='#ed956e' or d.color=='#c1ab91') then rest[#rest+1]=d end end
      return rest,tiles end""")
    for t in range(0,int(c.total)):
        if c.tick<t:C.step(s,1/60,empty)
        assert c.tick==t and w.cast
        f=C.frame(s,'sprite','h64c32')
        other,tiles=select(f,compare_hazards)
        trace.update(json.dumps([t,s.actors[1].hp,w.primary.hp,c.origin,c.dir,c.floor,c.spin,native(other)],
                                sort_keys=True,separators=(',',':')).encode())
        if not hp or hp[-1][1]!=a.hp:hp.append([t,a.hp])
        if ctx:
            runs,width=ctx.fitForeground(f,5504);minwidth=min(minwidth,width)
            n=len(runs) if width==640 else len(ctx.raster(f,640,360))
            if n>worst[1]:worst=[t,n]
            if canvas and t in (47,54,80,90):
                y=(47,54,80,90).index(t)*150;x=column*235
                bodyX=round((w.primary.x-s.camera)*640/960);bodyY=round(w.primary.y*360/540)
                im=pixels(ctx.raster(f,640,360),640).crop((bodyX-65,bodyY-84,bodyX+65,bodyY+2))
                canvas.paste(im.resize((200,132),Image.Resampling.NEAREST),(x,y+16))
                ImageDraw.Draw(canvas).text((x+3,y+1),f'WC04 {offset:+} / tick {t} / '+('base' if column==0 else 'candidate'))
        elif t in (54,90):
            s.packRectArt=False;raw=native(C.frame(s,'rect','h32c16').draws)
            s.packRectArt=True;packet=C.frame(s,'rect','h32c16')
            assert list(expand_rectangles({'draws':native(packet.draws),'rectBatches':native(packet.rectBatches)}))==raw
            web[t]=[len(raw),len(packet.draws),tiles];s.packRectArt=False
    return {'frames':int(c.total),'spin':bool(c.spin),'windows':native(c.move.windows),'locks':native(c.move.locks),
            'semanticTrace':trace.hexdigest(),'hpChanges':hp,'minWidth':minwidth,'worst640':worst,'webPacked':web}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('staged',type=Path);p.add_argument('out',type=Path);p.add_argument('--changed-hazards',action='store_true');a=p.parse_args()
    report={};canvas=Image.new('RGB',(940,600))
    with tempfile.TemporaryDirectory() as td:
        base=Path(td);(base/'MapleView.lua').write_bytes((a.gil.parent/'work'/a.gil.stem/'work/readback/MapleView.lua').read_bytes())
        for idx,offset in enumerate((-34,34,-105,105)):
            entries=[]
            for label,path in [('original',base),('candidate',a.staged)]:
                ctx,lua,tmp=instrument(a.gil.resolve(),path.resolve())
                img=canvas if idx<3 and (label=='candidate' or idx==0) else None
                entries.append(fight(ctx.C,lua,offset,ctx,img,0 if label=='original' else idx+1,not a.changed_hazards))
            assert entries[0]['semanticTrace']==entries[1]['semanticTrace'],offset
            lua,C=runtime();web=fight(C,lua,offset)
            assert web['hpChanges']==entries[1]['hpChanges']
            report[offset]={'original':entries[0],'candidate':entries[1],'web':web}
            print(offset,entries[1]['minWidth'],entries[1]['worst640'],flush=True)
    a.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8');canvas.save(a.out.with_suffix('.png'))
