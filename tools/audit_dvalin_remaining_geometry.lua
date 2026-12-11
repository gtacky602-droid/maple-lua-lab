-- Host-only replay of weekly-dvalin.lua at 60 Hz. The production module receives a
-- private context: body art is suppressed, damage is recorded instead of applied.
-- Hits are captured from the real collision calls:
--  * C.hitFieldArea / C.hitFieldCapsule arguments (body-overlap zones),
--  * the inline wind-bolt test, by swapping s.actors for probe feet during finish,
--  * the inline floor-hazard test, with probe feet on the floor line.
-- Drawings come from dragon.observe draw commands. Omen and afterglow inks are the
-- module's own dragon.vfxInks (an afterglow is a listed base colour with an alpha byte).
return function(C,loadModule)
 local function noop() end
 local frame
 local orbArt=C.drawDvalinWeeklyArt
 local ctx=setmetatable({drawBossPose=noop,combatEvent=noop,combatNumber=noop,coopContact=noop,
  bindFieldPartner=noop},{__index=C})
 ctx.drawDvalinWeeklyArt=function(f,x,y,pose,height,...)
  -- Orb sprites ride on the bolts or fall onto an area. The active fill is the
  -- attack drawing; an orb that touches a hit zone must lie entirely inside it.
  if pose=='orb' and frame then
   local tmp={draws={}}
   orbArt(tmp,x,y,pose,height,...)
   local group={}
   for _,d in ipairs(tmp.draws) do
    if d.kind=='rect' then group[#group+1]={d.x,d.y,d.w,d.h} end
   end
   frame.orb[#frame.orb+1]=group
  end
 end
 ctx.damageActor=function(_,a,amount,source,_,_,skill)
  -- source.x/y-30 is the closest point on the bolt's path: it names the bolt.
  if a.probe then frame.probe[#frame.probe+1]={a.x,a.y,skill or 'none',source.x or 0,(source.y or 0)-30} end
  return 0
 end
 ctx.hitFieldArea=function(_,source,_,l,r,top,_,bottom)
  frame.area[#frame.area+1]={l,top,r-l,(bottom or source.y)-top}
 end
 ctx.hitFieldCapsule=function(_,_,_,x0,x1,y,radius,_,vertical)
  frame.capsule[#frame.capsule+1]={x0,x1,y,radius,vertical or radius}
 end
 local dragon=loadModule('weekly-dvalin')(ctx)

 local function copy(t)
  if type(t)~='table' then return t end
  local r={}
  for k,v in pairs(t) do r[k]=copy(v) end
  return r
 end

 -- order: casts in sequence; second: order after an exposure; x: actor feet.
 -- breakAt: {move,tick} sets the shared guard to 0 before that tick's finish.
 return function(spec0,order,second,x,breakAt)
  local spec=copy(spec0)
  spec.opening=order;spec.secondCycle=second or order;spec.rotation=second or order
  local a={hp=100,maxhp=100,id=1,x=x,y=480,ground=true}
  local b={x=spec.center,y=spec.floorY,id=2,hp=spec.hp,maxhp=spec.hp}
  local s={t=0,active=1,camera=0,actors={a},events={},enemies={}}
  local w={primary=b,phase='combat'}
  dragon.spawn(s,w,spec)
  s.platforms={}
  for _,p in ipairs(spec.platforms) do s.platforms[#s.platforms+1]={x=p.x,y=p.y,w=p.w} end
  local serial=1000
  local function probe(list,px,py,ground)
   serial=serial+1
   list[#list+1]={x=px,y=py,hp=100,maxhp=100,id=serial,ground=ground,probe=true}
  end
  return function(n)
   frame={area={},capsule={},probe={},orb={},fill={},pale={},purple={},purpleCue={},omen={},fade={}}
   s.t=n/60
   dragon.prepare(s,w,spec,nil,1/60)
   local c=w.cast
   local id,tick=c and c.move.id,c and c.tick
   if breakAt and id==breakAt[1] and tick==breakAt[2] then w.guard=0 end
   -- Probe feet: the floor line for the hazard, and a window around each
   -- live or spawning bolt (old position, motion is under 8 px per tick).
   local probes={}
   local swept={}
   if w.hazard or c and c.move.kind=='floor' then
    for px=0,959 do for py=470,489 do probe(probes,px+.5,py+.5,true) end end
   end
   if c and c.move.kind=='bolts' and c.targets and w.guard>0 then
    for i=1,4 do
     local spawn,impact=i<=2 and 72 or 108,i<=2 and 132 or 168
     local p=c.bolts[i]
     if tick>=spawn and tick<=impact and not(p and p.ended) then
      local ox,oy=p and p.x or 480+(i%2==0 and 20 or -20),p and p.y or 210
      swept[i]={ox,oy}
      for px=math.floor(ox-45),math.ceil(ox+45) do
       for py=math.floor(oy-30),math.ceil(oy+80) do
        probe(probes,px+.5,py+.5,false)
       end
      end
     end
    end
   end
   -- Probes are new every tick and must be tested by both bolts of a pair, so the
   -- per-pair hit record is not allowed to remember them.
   if c then for _,seen in ipairs(c.seen) do
    if not getmetatable(seen) then setmetatable(seen,{__newindex=noop}) end
   end end
   s.actors=probes
   dragon.finish(s,w,spec)
   s.actors={a}
   if w.hazard then w.hazard.hits={} end
   -- Name the bolt of each projectile hit: the one whose swept segment holds the contact point.
   for i,from in pairs(swept) do
    local p=c.bolts[i]
    if p then from[3],from[4]=p.x,p.y end
   end
   for _,hit in ipairs(frame.probe) do
    if hit[3]~='WD05' then
     local best,owner=math.huge,0
     for i,g in pairs(swept) do if g[3] then
      local dx,dy=g[3]-g[1],g[4]-g[2]
      local length=dx*dx+dy*dy
      local u=length>0 and math.max(0,math.min(1,((hit[4]-g[1])*dx+(hit[5]-g[2])*dy)/length)) or 0
      local ex,ey=g[1]+u*dx-hit[4],g[2]+u*dy-hit[5]
      if ex*ex+ey*ey<best then best,owner=ex*ex+ey*ey,i end
     end end
     assert(best<1e-6,'projectile hit away from every bolt path')
     hit[6]=owner
    end
   end
   local f={weeklyBoss={},draws={}}
   dragon.observe(f,s,w,spec,'rect','standard')
   for _,d in ipairs(f.draws) do
    if d.kind=='rect' then
     local r={d.x,d.y,d.w,d.h}
     if d.color=='#51ddda44' then frame.fill[#frame.fill+1]=r
     elseif d.color=='#e3ffff' or d.color=='#e3ffff22' or d.color=='#e3ffff66' then frame.pale[#frame.pale+1]=r
     elseif d.color=='#c775f1' then frame.purple[#frame.purple+1]=r
     elseif d.color=='#c775f166' then frame.purpleCue[#frame.purpleCue+1]=r
     elseif dragon.vfxInks.omen[d.color] then frame.omen[#frame.omen+1]=r
     elseif dragon.vfxInks.fade[d.color:sub(1,7)] and #d.color==9 then frame.fade[#frame.fade+1]=r end
    end
   end
   frame.move=id;frame.tick=tick
   frame.hazardWarning=w.hazard and w.hazard.warning
   frame.hazardRemaining=w.hazard and w.hazard.remaining
   frame.guard=w.guard
   return frame
  end
 end
end
