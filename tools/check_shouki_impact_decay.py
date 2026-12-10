"""Replay WN01 through the real battle controller and its fitted RGBA foreground."""
import argparse
import json
from pathlib import Path
from audit_packed_roar import load_engine
from check_signora_ground_art import rgba_foreground
from experience import LEVELS

def capture(rb,out,full=False,thunder=False):
    lua,ctx=load_engine(rb,rb)
    view=(rb/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    lua.execute(view+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground\nend')(ctx)
    count=lua.eval("""function(runs,left,right,y)
     local colors={['#b94d2c']=true,['#ff8d44']=true,['#ffe790']=true,['#2869aa']=true,['#58b9ef']=true,['#cbf4fc']=true,['#59328a']=true,['#ba74ef']=true,['#eccaff']=true}
     local total=0
     for _,r in ipairs(runs)do if colors[r[5]] and r[1]>=left-1 and r[1]<right and r[2]>=y-104 and r[2]<y then total=total+r[3]*r[4] end end
     return total
    end""")
    out.mkdir(parents=True,exist_ok=True)
    trace=[]
    for direction in (-1,1):
        for variant in (('normal','left','right','both','restart') if thunder else ('pyro','cryo')):
            element='electro' if thunder else variant
            move='WN02' if thunder else 'WN01'
            C=ctx.C
            s=C.new(12);C.action(s,'story_start')
            C.grantExp(s,LEVELS[63]['maple_reference_total_exp_to_reach'],'quest')
            C.enterStoryNode(s,'sumeru-hub');C.enterStoryNode(s,'shouki-godmaking-arena')
            w,spec=C.currentWeeklyBoss(s)
            if thunder:
                for arm in ('left','right'):
                    if variant in (arm,'both') or (arm=='left' and variant=='restart'):
                        w.suppressed[arm]=w.clock+75 if variant=='restart' else 10000
            w.elementIndex=0 if element=='pyro' else 1
            a=s.actors[1];a.x,a.y,a.ground,a.inv=480+direction*185,480,True,0
            w.index=list(spec.orders[1].values()).index(move)+1;w.rest=0
            empty=lua.table();C.step(s,1/60,empty)
            assert w.cast.id==move and w.cast.element==element
            ctx.bindState(s)
            for t in range(1,201):
                while w.cast.t<t:C.step(s,1/60,empty)
                sample=t in (89,90,96,101,102,107,113,114,167,168,174,179,180,185,191,192)
                if thunder:sample=t in (60,72,78,83,89,108,120,126,131,137,156,168,174,179,185)
                if not full and not sample:continue
                f=C.frame(s,'sprite','h64c32')
                runs,width=ctx.fitForeground(f,5504)[:2]
                assert len(runs)<=5504
                center=w.cast.target if t<140 else 480+w.cast.dir*155
                if thunder:center=240 if t<97 else 720 if t<148 else 480
                ink=round(count(runs,center-s.camera-136,center-s.camera+136,spec.floorY)*(width/960)**2)
                if sample:rgba_foreground(runs,width).save(out/f'{direction}_{variant}_{t}.png')
                arms=[[a[k] for k in ('side','index','x','y','width','height','shoulderX','shoulderY')] for a in (f.weeklyBoss.giantArms or {}).values()]
                warning=[[a[k] for k in ('lo','hi','y','h','starts')] for a in f.weeklyBoss.warnings.values()]
                trace.append(dict(dir=direction,variant=variant,element=element,t=t,center=center,floor=spec.floorY,hp=[s.actors[1].hp,s.actors[2].hp,w.primary.hp],arms=arms,warning=warning,width=width,rects=len(runs),ink=ink))
    (out/'samples.json').write_text(json.dumps(trace,separators=(',',':')),encoding='utf8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('out',type=Path);p.add_argument('--full',action='store_true')
    p.add_argument('--thunder',action='store_true')
    args=p.parse_args();capture(args.base,args.out,args.full,args.thunder)
