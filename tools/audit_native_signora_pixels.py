"""Read-only instrumentation of R461's Signora draw calls and corresponding active collision boxes."""
import argparse
import json
from pathlib import Path
from audit_boss_geometry import SIGNORA,audit
from audit_native_signora import create

def instrument(source):
    start=source.index('modules["weekly-signora"]=function()')
    end=source.index('modules["',start+1)
    section=source[start:end]
    def insert(old,new):
        nonlocal section
        assert section.count(old)==1,old
        section=section.replace(old,new)
    insert('bp(s,w,spec,c,i,an,c.move.damage,c.element,true)',
        'table.insert(s._auditHit,{an.lo,an.y-an.h,an.hi-an.lo,an.h})\nbp(s,w,spec,c,i,an,c.move.damage,c.element,true)')
    insert('p.drawX,p.drawY=x,y','p.drawX,p.drawY=x,y\ntable.insert(s._auditHit,{x-p.radius,y-p.radius,2*p.radius,2*p.radius})')
    insert('local function J(x,y,al,X,S','local role\nlocal function J(x,y,al,X,S')
    insert("f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=al,h=X,color=S",
        "if role then table.insert(role,{x,y,al,X}) end\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=al,h=X,color=S")
    insert('do local b=by.shape','do local b=by.shape\nrole=by.active and f._damage or f._warning')
    if "J(b.hi-2,b.y-b.h,2,b.h,color)" in section:
        # Check the rectangle actually drawn on each edge, then rasterize its enclosed area.
        # The player can see through the middle of the native stroke-only warning.
        insert("J(b.hi-2,b.y-b.h,2,b.h,color)", """J(b.hi-2,b.y-b.h,2,b.h,color)
local top,bottom,left,right=table.unpack(role,#role-3,#role)
assert(top[1]==left[1] and bottom[1]==left[1] and top[3]==bottom[3])
assert(top[2]==left[2] and top[2]==right[2] and left[4]==right[4])
assert(right[1]+right[3]==left[1]+top[3] and bottom[2]+bottom[4]==top[2]+left[4])
assert(top[4]==2 and bottom[4]==2 and left[3]==2 and right[3]==2)
role[#role+1]={left[1],top[2],top[3],left[4]}""")
        # The separate particle/route layer conveys direction and is not a contact area.
        insert("if c.id=='WS07' then for _,warn in ipairs(ao(c,true))", "role=nil\nif c.id=='WS07' then for _,warn in ipairs(ao(c,true))")
    insert("if c.id=='WS04'and c.t>=117","role=nil\nif c.id=='WS04'and c.t>=117")
    insert('local x,y=p.drawX or p.x,p.drawY or p.y','local x,y=p.drawX or p.x,p.drawY or p.y\nrole=f._damage')
    insert("if c.id=='WS14'and e.underground then","role=nil\nif c.id=='WS14'and e.underground then\nrole=c.twister and f._damage")
    insert("if w.stage=='seal'or w.stage=='transform'then\nlocal h=", "role=nil\nif w.stage=='seal'or w.stage=='transform'then\nlocal h=")
    return source[:start]+section+source[end:]

START="""function(ctx)
 local function up(f,name)
  for i=1,100 do local k,v=debug.getupvalue(f,i);if k==name then return v end end;error(name)
 end
 local C=ctx.C
 local ctl=ctx.modules['weekly-signora']()(C)
 local tick=up(ctl.finish,'bF')
 local attack=up(tick,'ar')
 local begin=up(tick,'bs')
 return function(spec,key,side)
  local s=C.new(12);ctx.bindState(s)
  C.action(s,'story_start');C.enterStoryNode(s,'inazuma-town');C.enterStoryNode(s,'signora-ten-shrine-arena')
  local w=C.currentWeeklyBoss(s)
  w.stage=tonumber(key:sub(3,4))>=10 and 'pyro' or 'cryo'
  local a=s.actors[1];a.x,a.y,a.hp,a.maxhp=side<0 and 390 or 570,480,10000,10000
  s.actors[2].hp=0
  begin(s,w,spec,key)
  local c=w.cast
  return function(t)
   s.t=t/60;w.clock=t;s._auditHit={}
   attack(s,w,spec,c)
   local f={draws={},weeklyBoss={},_damage={},_warning={}}
   ctl.observe(f,s,w,spec,'sprite','h64c32')
   return t,s._auditHit,f._damage,f._warning
  end,1,c.move.total
 end
end"""

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path);parser.add_argument('overlay',type=Path);parser.add_argument('out',type=Path)
    parser.add_argument('--only',nargs='+',default=SIGNORA)
    args=parser.parse_args()
    from audit_packed_roar import load_engine
    lua,ctx=load_engine(args.base,args.overlay)
    # The trace owns its private Lua instance. No instrumented script is exported.
    module=args.overlay/'MapleLogic010.lua'
    lua.execute(instrument((module if module.is_file() else args.base/module.name).read_text(encoding='utf8')))(ctx)
    ctx.bindState=lua.eval('function() end')
    spec=next(s for s in ctx.refs[547].values() if s.controller=='signora')
    start=lua.eval(START)(ctx)
    args.max_distance,args.max_timing_frames,args.packed=8,0,None
    args.out.mkdir(exist_ok=True,parents=True)
    casts=[audit(start,spec,k,d,args.out,args) for k in args.only for d in (-1,1)]
    (args.out/'geometry.json').write_text(json.dumps(dict(casts=casts),separators=(',',':'))+'\n',encoding='utf8')
    print(sum(c['pass'] for c in casts),'/',len(casts))
    raise SystemExit(not all(c['pass'] for c in casts))
