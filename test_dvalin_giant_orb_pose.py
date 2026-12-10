"""Observe WD06 from a real rotation entry on each floor and after evading the lock."""
import argparse
import json
import tempfile
from pathlib import Path
from hashlib import sha256
from PIL import Image,ImageDraw
from runtime import runtime,native
from experience import LEVELS
from test_weekly_composed_tiles import instrument,pixels
from test_coop_local import expand_rectangles

def simulate(lua,C,zone,evade,ctx=None,board=None,row=0):
    s=C.new(12);C.action(s,'story_start');C.grantExp(s,LEVELS[19]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'mond-town');C.action(s,'story_accept:dvalin-weekly-commission');C.enterStoryNode(s,'dvalin-sky-arena')
    w,spec=C.currentWeeklyBoss(s);assert w and spec
    w.phase,w.cycle,w.index='combat',1,list(spec.rotation.values()).index('WD06')+1
    plat=spec.platforms[zone];center=plat.x+plat.w/2
    actor=s.actors[1];actor.x,actor.y,actor.ground,actor.inv=center,480,True,0;s.actors[2].hp=0
    empty=lua.table();trace=sha256();minimum=640;worst=[0,0];hp=[];lock=None;packed={}
    filter_body=lua.eval("""function(f) local rest={};local nums=0
     for _,d in ipairs(f.draws)do if d.source=='dvalin-weekly-body-source-v1.png' then nums=nums+1 else rest[#rest+1]=d end end
     return rest,nums end""")
    for t in range(1,300):
        if evade and t==61:
            escape=spec.platforms[1 if zone==2 else 2]
            actor.x=escape.x+escape.w/2
        C.step(s,1/60,empty);c=w.cast
        assert c.move.id=='WD06' and c.tick==t
        if t==60:lock=[c.zone,c.left,c.right,c.center];assert c.zone==zone
        if t>=60:assert [c.zone,c.left,c.right,c.center]==lock
        frame=C.frame(s,'sprite','h64c32')
        others,tiles=filter_body(frame)
        trace.update(json.dumps([t,w.primary.hp,actor.hp,c.zone,c.left,c.right,c.center,native(others)],
                                sort_keys=True,separators=(',',':')).encode())
        if not hp or hp[-1][1]!=actor.hp:hp.append([t,actor.hp])
        if ctx:
            fitted,width=ctx.fitForeground(frame,5504);minimum=min(minimum,width)
            n=len(fitted) if width==640 else len(ctx.raster(frame,640,360))
            if n>worst[1]:worst=[t,n]
            if board and t in [60,119,139,180]:
                x=[60,119,139,180].index(t)*320;y=row*206
                im=pixels(fitted,width).resize((320,180),Image.Resampling.NEAREST)
                board.paste(im,(x,y+22));ImageDraw.Draw(board).text((x+4,y+4),f'{["Original","WD06 candidate"][row]} / {t} / width {width}')
        elif t in (60,120,180):
            for profile in ('h48c32','h32c16'):
                s.packRectArt=False;raw=native(C.frame(s,'rect',profile).draws);s.packRectArt=True
                f=C.frame(s,'rect',profile);pkt={'draws':native(f.draws),'rectBatches':native(f.rectBatches)}
                assert list(expand_rectangles(pkt))==raw
                packed[f'{t}-{profile}']=[len(raw),len(pkt['draws']),tiles]
            s.packRectArt=False
    assert hp==([[1,140]] if evade else [[1,140],[180,112]])
    return {'ticks':299,'lock':lock,'hp':hp,'allNonBodyAndState':trace.hexdigest(),'minWidth':minimum,'worst640':worst,'packed':packed}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('stage',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    report={'baselineSHA256':sha256(a.gil.read_bytes()).hexdigest()};canvas=Image.new('RGB',(1280,412))
    with tempfile.TemporaryDirectory() as td:
        baseline=Path(td);(baseline/'MapleView.lua').write_bytes((a.gil.parent/'work'/a.gil.stem/'work/readback/MapleView.lua').read_bytes())
        for zone,evade in [(1,False),(2,False),(3,False),(2,True)]:
            key=f'zone{zone}'+('-escape' if evade else '')
            rows={}
            for n,(name,path) in enumerate([('baseline',baseline),('candidate',a.stage)]):
                ctx,lua,tmp=instrument(a.gil.resolve(),path.resolve())
                rows[name]=simulate(lua,ctx.C,zone,evade,ctx,canvas if key=='zone2' else None,n)
            assert rows['baseline']['allNonBodyAndState']==rows['candidate']['allNonBodyAndState']
            assert rows['candidate']['minWidth']==640
            if key in ('zone2','zone2-escape'):
                lua,C=runtime();rows['web']=simulate(lua,C,zone,evade)
            report[key]=rows;print(key,rows['candidate']['worst640'],flush=True)
    a.out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8');canvas.save(a.out.with_suffix('.png'))
