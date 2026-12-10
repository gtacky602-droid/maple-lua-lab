return function(C,D,exp)
 local function step(s)C.step(s,1/60,{})end
 local function init(cuts,key,side)
  local s=C.new(12);C.action(s,'story_start');C.grantExp(s,exp,'quest')
  C.enterStoryNode(s,'natlan-hub');C.enterStoryNode(s,'primal-fire-sundered-forge')
  local w,spec=C.currentWeeklyBoss(s)
  local a=s.actors[1];s.actors[2].hp=0
  a.x,a.y,a.ground,a.inv=spec.center,480,true,0
  w.form=2
  for i=1,cuts do
   w.cast,w.rest,w.cutPending=nil,0,true;step(s);assert(w.cast.key=='WG09')
   for t=1,spec.arena.cutTick do step(s) end
   assert(w.cuts==i)
  end
  a.x=side<0 and w.left+70 or spec.arena.right-70
  w.cast,w.rest,w.cutPending=nil,0,false
  for i,id in ipairs(spec.second)do if id==key then w.index=i end end
  step(s);assert(w.cast.key==key)
  a.hp,a.inv=a.maxhp,0
  return s,w,spec,a
 end
 local function geometry(cuts,origin,side)
  local s,w,spec,a=init(cuts,origin,side)
  local rows,probes,transitions={},{},{}
  local current=w.cast.key
  local lastDamage,totalDamage=0,0
  local original=C.combatEvent
  local hit=0
  C.combatEvent=function(state,kind,owner,target,amount,...)
   if owner==a.id and (kind=='primal:WG14:hit' or kind=='primal:WG15:hit') then hit=hit+amount end
   return original(state,kind,owner,target,amount,...)
  end
  local function observe()
   local f={weeklyBoss={},draws={}};D.observe(f,s,w,spec,'sprite','h48c32')
   local c=w.cast
   local z=f.weeklyBoss.primal.warnings[1]
   local ink={}
   if z then
    for _,d in ipairs(f.draws) do
     if d.kind=='rect' and (d.color=='#ffe394' or d.color=='#ff8d61' or d.color=='#bd9aff' or d.color=='#f5eaff') then
      local x=d.x+s.camera
      if (x==z.lo or x+d.w==z.hi) and d.y>=z.y-z.h-.01 and d.y<=z.y+4 then
       ink[#ink+1]={x,d.y,d.w,d.h,d.color}
      end
     end
    end
   end
   if c.key=='WG14' or c.key=='WG15' then
    rows[#rows+1]={c.key,c.t,z and {z.lo,z.y-z.h,z.hi,z.y+4,z.at} or false,ink,lastDamage,totalDamage}
   end
   if z and c.t==z.at then
    local beforeX,beforeY=a.x,a.y
    local mid=(z.lo+z.hi)/2;local centerY=z.y-z.h/2;local top,bottom=z.y-z.h,z.y+4
    local checks={}
    for _,point in ipairs({{z.lo-.01,centerY},{z.lo,centerY},{z.lo+.01,centerY},{z.hi-.01,centerY},{z.hi,centerY},{z.hi+.01,centerY},{mid,top-.01},{mid,top},{mid,top+.01},{mid,bottom-.01},{mid,bottom},{mid,bottom+.01}}) do
     a.x,a.y,a.hp,a.inv=point[1],point[2],a.maxhp,0
     D.probe(s,w,spec,{z},{},c.key=='WG14' and spec.damage.wave or spec.damage.catastrophe,c.key)
     checks[#checks+1]={a.x,a.y,a.maxhp-a.hp}
    end
    probes[#probes+1]={c.key,c.t,checks}
    a.x,a.y=beforeX,beforeY
   end
  end
  for i=1,2000 do
   if not w.cast then break end
   if w.cast.key~=current then
    transitions[#transitions+1]={current,w.cast.key,w.cast.trial and w.cast.trial.outcome or false};current=w.cast.key
   end
   observe()
   local c=w.cast
   -- Independent actor on each tick: suppress repeat-hit immunity only in this assay.
   a.x,a.y,a.hp,a.inv=(w.left+spec.arena.right)/2,spec.floorY,a.maxhp,0
   c.seen={}
   hit=0;D.finish(s,w,spec,1/60)
   lastDamage,totalDamage=hit,a.maxhp-a.hp
  end
  C.combatEvent=original
  assert(#transitions==1 and transitions[1][2]=='WG15')
  return rows,probes,transitions
 end
 return init,geometry
end
