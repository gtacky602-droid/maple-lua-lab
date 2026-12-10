"""Compare frame costs, body pose, and HP from two copies of R463's packed Azhdaha runtime."""
import argparse
import hashlib
import json
from pathlib import Path
from audit_packed_roar import load_engine
from audit_boss_geometry import read
from runtime import native

FIXTURE="""function(ctx,spec,key,side)
 local C=ctx.C;local s=C.new(12)
 ctx.bindState(s)
 C.action(s,'story_start');C.enterStoryNode(s,'liyue-harbor');C.enterStoryNode(s,'azhdaha-dragon-seal-arena')
 local w=C.currentWeeklyBoss(s)
 local requested,form,first,second=key:match('^(.-)@(%d)%.(%a+)%.(%a+)$')
 if requested then key=requested end
 local id=key:sub(1,4)
 w.pair={key:find('hydro') and 'hydro' or 'pyro',key:find('cryo') and 'cryo' or 'electro'}
 w.form=1
 if key:find('%.') or id=='WZ11' or id=='WZ12' or id=='WZ14' then w.form=3 elseif id=='WZ10' then w.form=2 end
 if requested then w.form=tonumber(form);w.pair={first,second} end
 local a=s.actors[1];a.x,a.y,a.hp,a.maxhp,a.ground,a.inv=side<0 and 380 or 690,480,10000,10000,true,0
 s.actors[2].hp=0
 local ctl=ctx.modules['weekly-azhdaha']()(C)
 local function up(f,key)
  for i=1,100 do local n,v=debug.getupvalue(f,i);if n==key then return v end end;error(key)
 end
 local tick=up(ctl.finish,'bg')
 up(tick,'an')(s,w,spec,id)
 assert(w.cast.variant==key)
 return s,w,w.cast,ctl,tick
end"""

TRACE="""function(ctx,spec,key,side,walk,stride)
 local s,w,c,ctl=fixture(ctx,spec,key,side);local C=ctx.C;local a=s.actors[1]
 local rows,fit,body={},{},{}
 for t=0,c.move.total-1 do
  if t>0 then C.step(s,1/60,{left=walk and side<0 and t>54,right=walk and side>0 and t>54}) end
  assert(w.cast==c and c.t==t)
  rows[#rows+1]={t,a.hp,a.x,a.y,w.primary.x,w.primary.y,w.form,w.phase}
  if stride>0 and t%stride==0 then
   local f=C.frame(s,'sprite','h64c32')
   local fitted,width=ctx.fitForeground(f,5504)
   local n=width==640 and #fitted or #ctx.raster(f,640,360)
   fit[#fit+1]={t,width,#fitted,n,#f.draws}
   local pose={}
   for _,d in ipairs(f.draws) do
    if d.source=='azhdaha-idle-source-v1.png' then
     pose[#pose+1]={d.x,d.y,d.w,d.h,d.rotation or 0,d.flip or false,d.opacity or 1,d.box or {}}
    end
   end
   body[#body+1]=pose
  end
 end
 return rows,fit,body
end"""

def engine(base,overlay):
    lua,ctx=load_engine(base,overlay)
    view=(base/'MapleView.lua').read_text(encoding='utf8')
    anchor='local workshop,workshopIndex=nil,1'
    assert view.count(anchor)==1
    lua.execute(view.split(anchor)[0]+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground;ctx.raster=raster\nend')(ctx)
    spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
    lua.globals().fixture=lua.eval(FIXTURE)
    return lua.eval(TRACE),ctx,spec

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('overlay',type=Path)
    p.add_argument('out',type=Path);p.add_argument('--stride',type=int,default=1);p.add_argument('--only',nargs='+')
    a=p.parse_args();engines=[engine(a.base,o) for o in (a.base,a.overlay)]
    keys=a.only or list(next(k for k in read('weekly-boss-spawns.json')['weeklyBosses'] if k['controller']=='azhdaha')['moves'])
    book={'limit':5504,'stride':a.stride,'moves':{}}
    for key in keys:
        cases=[]
        for side in (-1,1):
            for walk in (False,True):
                stride=a.stride if side==1 and not walk else 0
                runs=[[native(x) for x in fn(ctx,spec,key,side,walk,stride)] for fn,ctx,spec in engines]
                (old,oldfit,pose),(new,newfit,newpose)=runs
                assert old==new and pose==newpose,(key,side,walk,'HP/motion')
                fits=[]
                for left,right in zip(oldfit,newfit):
                    assert left[0]==right[0] and max(left[2],right[2])<=5504
                    fits.append([left[0],left[1:],right[1:]])
                cases.append(dict(side=side,walk=walk,frames=len(new),state_sha256=hashlib.sha256(json.dumps(new).encode()).hexdigest(),
                    body_sha256=hashlib.sha256(json.dumps(pose).encode()).hexdigest() if stride else None,
                    body_samples=sum(bool(v) for v in pose),hp_changes=[[r[0],r[1]]for l,r in zip(new,new[1:])if r[1]!=l[1]],compositor=fits))
        book['moves'][key]=cases
        a.out.parent.mkdir(parents=True,exist_ok=True)
        a.out.write_text(json.dumps(book,separators=(',',':'))+'\n',encoding='utf8')
        print(key,flush=True)
