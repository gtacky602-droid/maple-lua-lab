"""Trace field rectangles, projectile bodies and draw calls in the real Azhdaha controller."""
import argparse
import json
from pathlib import Path
import subprocess
from audit_boss_geometry import ROOT,audit,read,runtime

def instrument(src):
    def add(anchor, extra):
        nonlocal src
        assert src.count(anchor)==1,anchor
        src=src.replace(anchor,anchor+'\n'+extra)
    add('local function area(s,w,spec,c,group,b,amount,primary)',
        'table.insert(s._azHits,{b.lo,b.y-b.h,b.hi-b.lo,b.h})')
    add('local function orb(s,w,spec,c,o,x,radius)',
        'table.insert(s._azHits,{x-radius,o.y-radius,2*radius,2*radius})')
    # The physical scale tests player center +/-29 in x, and the 82-pixel-tall body in y.
    # Project onto the adjacent orb's standard player footprint: horizontal half-width 9,
    # vertical offsets 8..76 above feet. Expanded bounds recover the original tests exactly.
    add('     local hit=false', '     table.insert(s._azHits,{x-20,y-8,40,14})')
    add('local function rect(x,y,width,height,color,opacity)',
        'if f._azRole then table.insert(f._azRole,{x,y,width,height}) end')
    add('for _,warn in ipairs(warns(c,spec)) do local b=warn.shape',
        'f._azRole=warn.now and f._azDamage or f._azWarning')
    assert src.count("   if c.id=='WZ02' and c.t<264 then")==1
    src=src.replace("   if c.id=='WZ02' and c.t<264 then","   f._azRole=f._azWarning\n   if c.id=='WZ02' and c.t<264 then")
    add('for _,o in ipairs(c.objects) do\n    local age=c.t-o.start',
        "f._azRole=o.kind=='impact' and age<36 and f._azWarning or f._azDamage")
    if 'local active=not fire or age==1 or age==91' in src:
        add('local active=not fire or age==1 or age==91','f._azRole=active and f._azDamage or f._azWarning')
        add('    elseif o.kind==\'impact\' then\n     if age==0 then', 'f._azRole=f._azDamage')
    if '   if activeRear then' in src:
        add('   if activeRear then', 'f._azRole=f._azDamage')
    # Reset the capture before the tail, seams and artist's motion commands.
    anchor='  if w.tailing then\n   local x,y=e.x,e.y'
    src=src.replace(anchor,'  f._azRole=nil\n'+anchor)
    return src

START="""function(C,mod)
 local function up(f,name)
  for i=1,100 do local k,v=debug.getupvalue(f,i);if k==name then return v end end;error(name)
 end
 local Z=setmetatable({drawBossPose=function() end,drawFieldDisplayArt=function() end},{__index=C})
 local ctl=mod(Z)
 local tick=up(ctl.finish,'tick')
 local begin=up(tick,'start')
 return function(spec,key,side)
  local s=C.new(12)
  C.action(s,'story_start');C.enterStoryNode(s,'liyue-harbor');C.enterStoryNode(s,'azhdaha-dragon-seal-arena')
  local w=C.currentWeeklyBoss(s)
  local requested,form,firstChoice,secondChoice=key:match('^(.-)@(%d)%.(%a+)%.(%a+)$')
  if requested then key=requested end
  local first=key:find('hydro') and 'hydro' or 'pyro'
  local second=key:find('cryo') and 'cryo' or 'electro'
  w.pair={first,second};w.form=1
  local id=key:sub(1,4)
  if key:find('%.') or id=='WZ11' or id=='WZ12' or id=='WZ14' then w.form=3
  elseif id=='WZ10' then w.form=2 end
  if requested then w.form=tonumber(form);w.pair={firstChoice,secondChoice} end
  local a=s.actors[1];a.x,a.y,a.ground,a.hp,a.maxhp=side<0 and 380 or 690,480,true,10000,10000
  s.actors[2].hp=0
  begin(s,w,spec,id)
  local c=w.cast
  assert(c.variant==key)
  return function(t)
   s._azHits={};s.t=t/60
   tick(s,w,spec)
   local f={weeklyBoss={},draws={},_azDamage={},_azWarning={}}
   ctl.observe(f,s,w,spec,'sprite','h64c32')
   return t,s._azHits,f._azDamage,f._azWarning
  end,1,c.move.total
 end
end"""

def azhdaha_start(lua,core,module_ref=None):
    path='weekly-azhdaha.lua'
    src=(subprocess.check_output(['git','show',module_ref+':'+path],cwd=ROOT).decode('utf8') if module_ref
         else (ROOT/path).read_text(encoding='utf8'))
    return lua.eval(START)(core,lua.execute(instrument(src)))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--only',nargs='+')
    parser.add_argument('--module-ref')
    args=parser.parse_args()
    lua,core=runtime()
    start=azhdaha_start(lua,core,args.module_ref)
    data=next(v for v in read('weekly-boss-spawns.json')['weeklyBosses'] if v['controller']=='azhdaha')
    spec=lua.table_from(data,recursive=True)
    keys=args.only or list(data['moves'])
    args.max_distance,args.max_timing_frames,args.packed=8,0,None
    args.out.mkdir(parents=True,exist_ok=True)
    casts=[audit(start,spec,k,d,args.out,args) for k in keys for d in (-1,1)]
    (args.out/'geometry.json').write_text(json.dumps(dict(casts=casts),separators=(',',':'))+'\n',encoding='utf8')
    print(sum(c['pass'] for c in casts),'/',len(casts),'cases,',sum(c['frames_checked'] for c in casts),'frames')
    raise SystemExit(not all(c['pass'] for c in casts))
