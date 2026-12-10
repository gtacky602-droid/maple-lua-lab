"""Probe the terminal's genuine half-step acceptance, and independently test grounded floor edges."""
import argparse
import json
from pathlib import Path
import sys
import shutil
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from runtime import runtime
from test_weekly_composed_tiles import instrument
from test_shouki_compact_cast_budget import setup


def audit(stage,overlay,out,legacy=False):
    out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temp:
        if stage:
            base=stage.parent/'work'/stage.stem/'work/readback'
            shutil.copyfile(base/'MapleView.lua',Path(temp)/'MapleView.lua')
            if overlay:shutil.copyfile(overlay/'MapleLogic010.lua',Path(temp)/'MapleLogic010.lua')
            ctx,lua,harness=instrument(stage,Path(temp));C=ctx.C
        else:
            lua,C=runtime();ctx=type('Host',(),{'C':C})()
        core,floors=[],[]
        for x in (268,692):
            for branch in ('shield','trial','trial-locked'):
                def start():
                    s,w,spec=setup(ctx,lua,'WN01',x)
                    w.stage='p2' if branch=='shield' else 'trial';w.stageTick=65;w.cast=None;w.shield=100
                    w.rest=10000;w.autoAt=10000;w.trialLeft=1 if branch=='trial-locked' else 0;w.charge=100
                    a=s.actors[1];a.dir=1 if x<480 else -1
                    return s,w,spec
                s,w,spec=start()
                f=C.frame(s,'sprite','h64c32');hint=f.weeklyBoss.shouki.core
                assert bool(hint.exposed)==(branch!='trial-locked')
                shapes=[d for d in f.draws.values() if d.color=='#a1ffe3']
                assert bool(shapes)==(bool(hint.exposed) and not legacy)
                if shapes:
                    bounds=[min(d.x for d in shapes),min(d.y for d in shapes),max(d.x+d.w for d in shapes),max(d.y+d.h for d in shapes)]
                    assert bounds==[hint.x-23,hint.y-25,hint.x+23,hint.y+25]
                    if stage:
                        runs,width=ctx.fitForeground(f,5504)
                        actual=[r for r in runs.values() if r[5]=='#a1ffe3']
                        screen=[min(r[1] for r in actual),min(r[2] for r in actual),max(r[1]+r[3] for r in actual),max(r[2]+r[4] for r in actual)]
                        assert max(abs(a-b)*width/960 for a,b in zip(bounds,screen))<=2
                if branch=='trial-locked':
                    C.action(s,'encounter_interact');assert not w.aim
                    core.append(dict(x=x,branch=branch,exposed=False));continue
                # Feed the real tick function stationary shots just inside, at and outside each edge.
                for dx,dy in [(0,0),(-22.99,-24.99),(22.99,24.99),(-23,0),(23,0),(0,-25),(0,25),(-23.01,0),(0,25.01)]:
                    s,w,spec=start();C.action(s,'encounter_interact');C.action(s,'encounter_confirm')
                    q=w.aim;assert q
                    q.tick=60;q.fired=True
                    w.shot=lua.table_from(dict(x=hint.x+dx,y=hint.y+dy,dx=0,dy=0))
                    C.step(s,1/60,lua.table())
                    accepted=w.stage=='collapse' if branch=='trial' else w.shield<100
                    assert accepted==(abs(dx)<23 and abs(dy)<25),(branch,dx,dy)
                    core.append(dict(x=x,branch=branch,dx=dx,dy=dy,accepted=accepted))
                for aim in ('left','core','right','cancel'):
                    s,w,spec=start();C.action(s,'encounter_interact')
                    if aim=='cancel':
                        C.action(s,'encounter_cancel');assert not w.aim and w.charge==100
                        core.append(dict(x=x,branch=branch,aim=aim,charge=w.charge))
                    else:
                        C.action(s,'encounter_target:'+aim);C.action(s,'encounter_confirm')
                        fired,hit_at=None,None
                        tracked=0;visible=0;trajectory=None
                        for t in range(1,181):
                            C.step(s,1/60,lua.table())
                            aiming=C.frame(s,'sprite','h64c32')
                            target=aiming.weeklyBoss.shouki.core
                            outline=[d for d in aiming.draws.values() if d.color=='#a1ffe3']
                            assert bool(outline)==(bool(target and target.exposed) and not legacy)
                            if outline:
                                edges=[min(d.x for d in outline),min(d.y for d in outline),max(d.x+d.w for d in outline),max(d.y+d.h for d in outline)]
                                assert edges==[target.x-23,target.y-25,target.x+23,target.y+25]
                                visible+=1
                            tracked+=1
                            if w.charge==0 and fired is None:
                                fired=t;trajectory=dict(target=[w.aim.tx,w.aim.ty],launch=[w.aim.launchX,w.aim.launchY],speed=spec.charge.shotSpeed)
                            if w.stage=='collapse' or (branch=='shield' and w.shield<100):
                                hit_at=t;break
                            if fired and not w.aim and not w.shot:break
                        assert fired==60 and bool(hit_at)==(aim=='core'),(x,branch,aim,fired,hit_at)
                        core.append(dict(x=x,branch=branch,aim=aim,fired=fired,hit=hit_at,frames=tracked,targetVisibleFrames=visible,trajectory=trajectory))
        for element,width in [('pyro',141),('cryo',141),('pyro',80),('cryo',80),('cryo',176)]:
            for dx,dy,ground in [(0,0,True),(width/2-.01,4.99,True),(-width/2+.01,-4.99,True),
                                 (width/2,0,True),(-width/2,0,True),(0,5,True),(0,-5,True),(0,0,False)]:
                s,w,spec=setup(ctx,lua,'WN01',300);a=s.actors[1]
                w.floors[1]=lua.table_from(dict(x=480,width=width,element=element,expires=w.clock+5))
                a.x,a.y,a.ground=480+dx,spec.floorY+dy,ground
                # The encounter's finish consumes the grounded foot before movement can alter that test point.
                factory=ctx.modules['weekly-shouki']() if stage else lua.execute((ROOT/'weekly-shouki.lua').read_bytes())
                controller=factory(C)
                old=a.hp;controller.finish(s,w,spec,1/60)
                taken=a.hp<old
                assert taken==(ground and abs(dx)<width/2 and abs(dy)<5),(element,width,dx,dy,ground,taken)
                for _ in range(4):controller.finish(s,w,spec,1/60)
                assert len(w.floors)==0
                floors.append(dict(element=element,width=width,dx=dx,dy=dy,ground=ground,hit=taken))
        if stage:harness.cleanup()
    (out/'core-floor.json').write_text(json.dumps(dict(core=core,floors=floors),separators=(',',':'))+'\n',encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--stage',type=Path);p.add_argument('--overlay',type=Path)
    p.add_argument('--legacy',action='store_true',help='Measure the old shot without the new target outline')
    a=p.parse_args();audit(a.stage and a.stage.resolve(),a.overlay,a.out,a.legacy)
