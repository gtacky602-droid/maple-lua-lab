"""Inspect WA10 through both read-back battle and final packed foreground."""
import argparse
import json
from pathlib import Path
from audit_packed_roar import load_engine
from check_signora_ground_art import rgba_foreground

def capture(base, out, full=False):
    lua, ctx = load_engine(base,base)
    view=(base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    lua.execute(view+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground\nend')(ctx)
    out.mkdir(parents=True,exist_ok=True)
    count_ink=lua.eval("""function(runs,x,width)
      local ink={['#acfcff']=true,['#55d7ff']=true,['#248ee4']=true}
      local counts={0,0,0}
      for _,r in ipairs(runs)do
       if ink[r[5]] then
        local zone=r[1]<x-10 and 1 or r[1]>x+10 and 3 or 2
        counts[zone]=counts[zone]+r[3]*r[4]*(width/960)^2
       end
      end
      return counts
    end""")
    summary=[]
    for direction in (-1,1):
        spec=next(v for v in ctx.refs[547].values() if v.controller=='andrius')
        s=ctx.C.new(12)
        ctx.C.action(s,'story_start')
        ctx.C.enterStoryNode(s,'mond-town')
        ctx.C.enterStoryNode(s,'andrius-wolf-ring')
        w=s.weeklySlots[spec.id]
        w.phase,w.awakened,w.transitioned,w.stage='combat',True,True,'P2'
        w.primary.dir=direction
        w.cast=lua.table_from(dict(move=spec.moves.WA10,tick=0,origin=w.primary.x,originY=w.primary.y,dir=direction,variant='melee',total=252,seen=[{},{},{}],counts={},bolts={}),recursive=True)
        a=s.actors[1]
        a.x,a.y,a.inv,a.ground=w.primary.x+direction*90,480,0,True
        ctx.bindState(s)
        empty=lua.table()
        for t in range(1,193):
            ctx.C.step(s,1/60,empty)
            assert w.cast.tick==t
            sample=t in {107,108,114,119,120,137,138,144,149,150,167,168,174,179,180}
            if not (sample or full): continue
            frame=ctx.C.frame(s,'sprite','h64c32')
            runs,width=ctx.fitForeground(frame,5504)[:2]
            assert len(runs)<=5504
            inks=[round(v) for v in count_ink(runs,w.cast.origin-s.camera,width).values()]
            if sample:
                rgba_foreground(runs,width).save(out/f'{direction}_{t}.png')
            summary.append(dict(t=t,dir=direction,origin=w.cast.origin,camera=s.camera,width=width,rectangles=len(runs),ink=inks,heroHP=a.hp,allyHP=s.actors[2].hp,bossHP=w.primary.hp))
    (out/'samples.json').write_text(json.dumps(summary),encoding='utf8')
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('base',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--full',action='store_true')
    args=p.parse_args()
    capture(args.base,args.out,args.full)
