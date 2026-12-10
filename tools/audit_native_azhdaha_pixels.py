"""Measure R463+ packed Azhdaha VFX using its issued damage predicates and rectangle commands."""
import argparse
import hashlib
import json
from pathlib import Path
from audit_boss_geometry import audit,read,rectangles
from audit_native_azhdaha import FIXTURE
from audit_packed_roar import load_engine

def instrument(text):
    i=text.index('modules["weekly-azhdaha"]=function()');j=text.index('modules["',i+1)
    source=text[i:j]
    def append(before,after):
        nonlocal source
        assert source.count(before)==1,before
        source=source.replace(before,before+'\n'+after)
    append('local function ag(s,w,spec,c,m,b,aa,D)','table.insert(s._hits,{b.lo,b.y-b.h,b.hi-b.lo,b.h})')
    append('local function bk(s,w,spec,c,o,x,ab)','table.insert(s._hits,{x-ab,o.y-ab,2*ab,2*ab})')
    append('local hit=false\nfor _,a in ipairs(s.actors)do','if a==s.actors[1] then table.insert(s._hits,{x-20,y-8,40,14}) end')
    paint='local function j(x,y,v,aS,n,tint)' if 'local function j(x,y,v,aS,n,tint)' in source else 'local function j(x,y,v,aS,n)'
    append(paint,'if f._role then table.insert(f._role,{x,y,v,aS}) end')
    append('\nfor _,ah in ipairs(aH(c,spec))do local b=ah.shape','f._role=ah.now and f._d or f._w')
    anchor="if c.id=='WZ02'and c.t<264 then"
    assert source.count(anchor)==1;source=source.replace(anchor,'f._role=f._w\n'+anchor)
    append('for _,o in ipairs(c.objects)do\nlocal U=c.t-o.start',
           "f._role=o.kind=='impact' and U<36 and f._w or f._d")
    if 'local active=not fire or U==1 or U==91' in source:
        append('local active=not fire or U==1 or U==91','f._role=active and f._d or f._w')
        source=source.replace('if U==0 then j(o.drawX-20','if U==0 then f._role=f._d;j(o.drawX-20')
    tail="if w.tailing then\nlocal x,y=e.x,e.y"
    assert source.count(tail)==1
    source=source.replace(tail,'f._role=nil\n'+tail)
    append('local age=c.t-window[1]', 'f._role=age>=0 and c.t<window[2] and f._d or nil')
    append('   for _,ah in ipairs(aH(c,spec))do local b=ah.shape','f._role=ah.now and f._d or f._w')
    append('    local b=warn.shape','f._role=warn.now and f._d or f._w')
    return text[:i]+source+text[j:]

START="""function(ctx)
 return function(spec,key,dir)
  local s,w,c,ctl,tick=fixture(ctx,spec,key,dir)
  return function(t)
   s.t=t/60;s._hits={}
   tick(s,w,spec)
   local f={weeklyBoss={},draws={},_d={},_w={}}
   ctl.observe(f,s,w,spec,'sprite','h64c32')
   return t,s._hits,f._d,f._w
  end,1,c.move.total
 end
end"""
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('overlay',type=Path)
    p.add_argument('out',type=Path);p.add_argument('--only',nargs='+')
    args=p.parse_args()
    lua,ctx=load_engine(args.base,args.overlay)
    mod=args.overlay/'MapleLogic010.lua'
    lua.execute(instrument((mod if mod.is_file() else args.base/mod.name).read_text(encoding='utf8')))(ctx)
    ctx.bindState=lua.eval('function() end');lua.globals().fixture=lua.eval(FIXTURE)
    start=lua.eval(START)(ctx)
    spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
    moves=args.only or list(next(v for v in read('weekly-boss-spawns.json')['weeklyBosses'] if v['controller']=='azhdaha')['moves'])
    args.max_distance,args.max_timing_frames,args.packed=8,0,None
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for key in moves:
        for direction in (-1,1):
            digest=hashlib.sha256()
            def tracked(spec,key,side):
                step,lo,hi=start(spec,key,side)
                def measure(t):
                    tick,hits,active,warn=step(t)
                    digest.update(json.dumps([tick,rectangles(hits)],separators=(',',':')).encode()+b'\n')
                    return tick,hits,active,warn
                return measure,lo,hi
            row=audit(tracked,spec,key,direction,args.out,args)
            row['per_tick_hit_boxes_sha256']=digest.hexdigest()
            rows.append(row)
    (args.out/'geometry.json').write_text(json.dumps(dict(casts=rows),separators=(',',':'))+'\n',encoding='utf8')
    print(sum(v['pass'] for v in rows),'/',len(rows))
    raise SystemExit(not all(v['pass'] for v in rows))
