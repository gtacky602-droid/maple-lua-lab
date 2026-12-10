"""Replay fixed native Signora casts and compare HP, collision envelopes and composited load."""
import argparse
import hashlib
import json
from pathlib import Path
from audit_boss_geometry import SIGNORA
from audit_packed_roar import load_engine
from runtime import native

TRACE="""function(ctx,spec,key,side,walk,stride)
 local C=ctx.C
 local s=C.new(12);ctx.bindState(s)
 C.action(s,'story_start');C.enterStoryNode(s,'inazuma-town');C.enterStoryNode(s,'signora-ten-shrine-arena')
 local w=C.currentWeeklyBoss(s);assert(w and w.primary)
 local a=s.actors[1];a.x,a.y,a.hp,a.maxhp,a.ground,a.inv=side<0 and 390 or 570,480,10000,10000,true,0
 s.actors[2].hp=0
 w.stage=tonumber(key:sub(3,4))>=10 and 'pyro' or 'cryo'
 local ctl=ctx.modules['weekly-signora']()(C)
 local function up(f,name)
  for i=1,100 do local k,v=debug.getupvalue(f,i);if k==name then return v end end;error(name)
 end
 local tick=up(ctl.finish,'bF')
 up(tick,'bs')(s,w,spec,key)
 local c=w.cast
 local bands=up(up(tick,'ar'),'aK')
 local rows,fit={},{}
 for t=0,c.move.total-1 do
  if t>0 then C.step(s,1/60,{left=walk and t>54 and side<0,right=walk and t>54 and side>0}) end
  assert(w.cast==c and c.t==t)
  local row={t,a.hp,a.x,a.y}
  for i,win in ipairs(c.move.windows) do if t>=win[1] and t<win[2] then
   local g=bands(c,i)
   if c.id=='WS14' and i<3 then g={lo=c.twister-45,hi=c.twister+45,y=c.floor,h=111} end
   row[#row+1]={g.lo,g.hi,g.y-g.h,g.y}
  end end
  for _,p in ipairs(c.projectiles) do
   row[#row+1]={p.drawX-p.radius,p.drawX+p.radius,p.drawY-p.radius,p.drawY+p.radius}
  end
  rows[#rows+1]=row
  if stride>0 and (t%stride==0 or t==c.move.total-1) then
   local f=C.frame(s,'sprite','h64c32')
   local out,width=ctx.fitForeground(f,5504)
   local n=width==640 and #out or #ctx.raster(f,640,360)
   fit[#fit+1]={t,width,#out,n,#f.draws}
  end
 end
 return rows,fit
end"""

def create(base,overlay):
    engine,ctx=load_engine(base,overlay)
    view=overlay/'MapleView.lua'
    view=(view if view.is_file() else base/'MapleView.lua').read_text(encoding='utf8')
    marker='local workshop,workshopIndex=nil,1'
    assert view.count(marker)==1
    engine.execute(view.split(marker)[0]+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground;ctx.raster=raster\nend')(ctx)
    spec=next(s for s in ctx.refs[547].values() if s.controller=='signora')
    return engine.eval(TRACE),ctx,spec

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path);p.add_argument('overlay',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--only',nargs='+',default=SIGNORA);p.add_argument('--stride',type=int,default=12)
    args=p.parse_args()
    engines=[create(args.base,loc) for loc in (args.base,args.overlay)]
    result={'limit':5504,'compositor_stride':args.stride,'moves':{}}
    for key in args.only:
        cases=[]
        for side in (-1,1):
            for walk in (False,True):
                # Combat runs every tick in every case. Composite only for the stationary right-facing test.
                stride=args.stride if side==1 and not walk else 0
                pairs=[fn(ctx,spec,key,side,walk,stride) for fn,ctx,spec in engines]
                attacks,usage=zip(*[(native(rows),native(fit)) for rows,fit in pairs])
                assert attacks[0]==attacks[1],(key,side,walk,'HP or geometry')
                fitted=[]
                for old,new in zip(*usage):
                    assert old[0]==new[0] and old[4]==new[4] and max(old[2],new[2])<=5504
                    fitted.append([old[0],old[1:4],new[1:4]])
                rows=attacks[0]
                cases.append(dict(side=side,walk=walk,ticks=len(rows),health_start=rows[0][1],
                    hits=[[r[0],r[1]] for prev,r in zip(rows,rows[1:]) if prev[1]!=r[1]],
                    trace_sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest(),
                    compositor=fitted))
        result['moves'][key]=cases
        print(key,flush=True)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
