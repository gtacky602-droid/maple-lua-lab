"""Measure Heretic casts with the named readback's complete foreground compositor."""
import argparse
import json
from pathlib import Path
from audit_packed_roar import load_engine
from runtime import native

TRACE="""function(ctx,spec,key)
 local C=ctx.C
 local s=C.new(12);ctx.bindState(s)
 C.action(s,'story_start');C.enterStoryNode(s,'sumeru-hub');C.enterStoryNode(s,'sumeru-heretic-lattice')
 local w=C.currentWeeklyBoss(s)
 local a=s.actors[1];a.x,a.y,a.hp,a.maxhp,a.inv=480,480,10000,10000,0
 s.actors[2].hp=0
 local moves=ctx.modules['weekly-heretic-attacks']()(C)
 local ctl=ctx.modules['weekly-heretic']()(C,moves)
 local function up(f,name)
  for i=1,100 do local k,v=debug.getupvalue(f,i);if k==name then return v end end;error(name)
 end
 local c=up(up(ctl.finish,'ac'),'Y')(s,w,spec,key)
 local rows={}
 for t=0,c.move.total-1 do
  if t>0 then C.step(s,1/60,{}) end
  if t<c.move.total-1 then assert(w.cast.key==key and w.cast.t==t) end
  local f=C.frame(s,'sprite','h64c32')
  local fitted,width=ctx.fitForeground(f,5504)
  local full=width==640 and #fitted or #ctx.raster(f,640,360)
  rows[#rows+1]={t,width,#fitted,full,#f.draws}
 end
 return rows
end"""

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path);p.add_argument('overlay',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--only',nargs='+',default=['WH02','WH03','WH09','WH15','WH16'])
    args=p.parse_args()
    engine,ctx=load_engine(args.base,args.overlay)
    view=(args.base/'MapleView.lua').read_text(encoding='utf8')
    end='local workshop,workshopIndex=nil,1'
    assert view.count(end)==1
    # Retain the rendering functions and state exactly as compiled in this stage.
    # Stop before binding editor widgets. The isolated runner never opens the game.
    engine.execute(view[:view.index(end)]+'ctx.fitForeground=fitForeground;ctx.raster=raster;ctx.bindState=function(v)s=v end\nend')(ctx)
    sample=engine.eval(TRACE)
    spec=next(b for b in ctx.refs[547].values() if b.controller=='heretic')
    out=dict(columns=['tick','width','fitted','raw640','commands'],limit=5504,casts={})
    for key in args.only:
        frames=native(sample(ctx,spec,key))
        out['casts'][key]=dict(frames=frames,peak=max(frames,key=lambda r:r[2]),
                max640=max(r[3] for r in frames),min_width=min(r[1] for r in frames))
        print(key,out['casts'][key]['peak'],out['casts'][key]['min_width'],flush=True)
    args.output.write_text(json.dumps(out,separators=(',',':'))+'\n',encoding='utf8')
