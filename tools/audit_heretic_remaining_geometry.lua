-- Heretic moves the common adapter cannot replay: WH01 (warp), WH10 (form change),
-- WH13 (chant trial and its branches), WH14 (holed push walls inside WH13),
-- WH19 (exposure) and WH20 (name-only management item).
-- The production controller is stepped through prepare/finish at 60 Hz. Damage is
-- captured from the real impact()/inside() calls and drawings from the real
-- observe() -> hazards() draw commands, like tools/audit_heretic_geometry.lua.
return function(C,loadModule)
 local function noop() end
 local frame={hit={},damageCalls=0,impactCalls=0}
 local ctx=setmetatable({drawTallerHumanArt=noop,hereticWeeklyArt=setmetatable({},{__index=function() return {profiles={legacy={height=150}}} end}),combatNumber=noop,
  combatEvent=function(s,kind,actor,target,value)
   s.events[#s.events+1]={kind=kind,actor=actor,target=target,value=value}
  end,
  damageActor=function() frame.damageCalls=frame.damageCalls+1;return 0 end},{__index=C})
 local function up(fn,key)
  for i=1,100 do
   local k,v=debug.getupvalue(fn,i)
   if k==key then return v,i end
   if not k then break end
  end
  error('Missing runtime upvalue '..key)
 end

 local function instrument(attacks,boss)
  local impact,impactIndex=up(attacks.tick,'impact')
  local inside,insideIndex=up(impact,'inside')
  local projectile=false
  local cache={}
  debug.setupvalue(attacks.tick,impactIndex,function(s,w,c,group,...)
   frame.impactCalls=frame.impactCalls+1
   projectile=type(group)=='string' and group:sub(1,4)=='shot'
   impact(s,w,c,group,...)
   projectile=false
  end)
  -- Same predicate sampling as the common Heretic adapter. The verdict never
  -- succeeds here, so the probe actor is never damaged and no ledger hides a zone.
  debug.setupvalue(impact,insideIndex,function(_,zone)
   local k=table.concat({zone.lo,zone.hi,zone.y,zone.h,projectile and 1 or 0},',')
   local row=cache[k]
   if not row then
    local p={x=(zone.lo+zone.hi)/2,y=zone.y-zone.h/2,hp=1}
    local l,r,t,bottom
    for x=0,959 do
     p.x=x+.5
     if inside(p,zone) then l=l or x;r=x+1 end
    end
    p.x=(zone.lo+zone.hi)/2
    for y=-128,667 do
     p.y=y+.5
     if inside(p,zone) then t=t or y;bottom=y+1 end
    end
    if projectile and bottom then bottom=bottom-78 end
    row=l and t and bottom>0 and t<540 and {l,t,r-l,bottom-t} or {}
    cache[k]=row
   end
   if #row>0 then frame.hit[#frame.hit+1]=row end
   return false
  end)
  local hazards,hazardsIndex=up(boss.observe,'hazards')
  debug.setupvalue(boss.observe,hazardsIndex,function(f,...)
   local n=#f.draws
   local result=hazards(f,...)
   frame.hazardRange={n+1,#f.draws}
   return result
  end)
 end

 local function classify(f,s)
  local damage,warning={},{}
  local outside=0
  local lo,hi=0,-1
  if frame.hazardRange then lo,hi=frame.hazardRange[1],frame.hazardRange[2] end
  for i,d in ipairs(f.draws) do
   local row={d.x+s.camera,d.y,d.w,d.h}
   local attack=d.opacity==.23 or (d.opacity==.82 and row[1]+row[3]>.5 and row[1]<959.5 and row[2]+row[4]>.5 and row[2]<539.5)
   if i>=lo and i<=hi then
    if attack then damage[#damage+1]=row
    elseif d.opacity==.53 then warning[#warning+1]=row end
   elseif attack then outside=outside+1 end
  end
  return damage,warning,outside
 end

 -- dir=-1: boss faces left (actor on the left); dir=1 mirrored.
 return function(spec,move,dir,branch)
  frame.hit,frame.damageCalls,frame.impactCalls=({}),0,0
  local attacks=loadModule('weekly-heretic-attacks')(ctx)
  local boss=loadModule('weekly-heretic')(ctx,attacks)
  instrument(attacks,boss)
  local a={hp=100,maxhp=100,id=1,x=dir==-1 and 272 or 688,y=480,ground=true}
  local s={t=0,active=1,camera=0,actors={a},events={},enemies={},hits=0,damage=0}
  local e={x=dir==-1 and 686 or 274,y=480,id=2,dir=dir,hp=spec.hp,maxhp=spec.hp}
  local w={primary=e}
  boss.spawn(s,w,spec);boss.attach(s,w)
  e.x,e.dir=dir==-1 and 686 or 274,dir
  local startCast=up(up(boss.finish,'tick'),'start')
  local trial=move=='WH13' or move=='WH14' or move=='WH19' and branch=='afterchant'
  if move=='WH01' or move=='WH10' then w.form=1
  else w.form=2;w.stage='p2';e.hp=spec.p2Hp end
  if trial then w.trialId=dir==-1 and 0 or 1 end
  local key=trial and 'WH13' or move
  local c=startCast(s,w,spec,key)
  if move=='WH10' then e.hp=spec.p2Hp end -- P1 HP is spent when WH10 starts
  local mode=trial and (move=='WH13' and branch or move=='WH19' and 'success' or 'fail')
  local serial=0
  local function drive()
   local cast=w.cast
   if not cast or cast.key~='WH13' then return end
   serial=serial+1
   if (mode=='open' or mode=='success') and not cast.brokenAt and #w.anchors>0 and cast.t+1>=160 then
    w.anchors[1].onCastContact(s,{id=1,impactEvent=serial})
   elseif mode=='success' and cast.brokenAt and cast.chant>0 then
    e.onCastContact(s,{id=1,impactEvent=serial},nil,1,'#ffffff',nil)
   end
  end
  local function step()
   frame.hit={};frame.damageCalls=0;frame.impactCalls=0;frame.hazardRange=nil
   local before=#s.events
   if move=='WH20' then
    -- total=null: the controller would compare against nil. Probe the attack
    -- module and drawing for 60 ticks; nothing schedules this card.
    c.t=c.t+1;attacks.tick(s,w,spec,c)
   else
    boss.prepare(s,w,spec,nil,1/60);drive();boss.finish(s,w,spec,1/60)
   end
   local pushes=0
   for i=before+1,#s.events do if s.events[i].kind=='heretic:WH14:push' then pushes=pushes+1 end end
   return pushes
  end
  local function observe()
   frame.hazardRange=nil
   local f={draws={},weeklyBoss={}}
   boss.observe(f,s,w,spec,'rect','standard')
   return classify(f,s)
  end
  -- Advance to the measured segment.
  local child
  if move=='WH19' and branch=='afterchant' then
   while w.cast==c do step() end
   assert(w.cast.key=='WH19','chant did not succeed')
   c=w.cast
  elseif move=='WH14' then
   local want=branch=='floor' and 1 or 2
   while not (c.child and c.child.key=='WH14' and c.wallIndex==want) do
    assert(w.cast==c,'WH14 child not reached');step()
   end
   child=c.child
  end
  local outcome
  local started=false
  return function()
   local pushes=0
   if started then
    if move=='WH20' and c.t>=60 then return nil end
    pushes=step()
    if w.cast~=c or child and c.child~=child then
     outcome=w.cast and w.cast.key or 'none'
     return nil
    end
   end
   started=true
   local hit=frame.hit
   local damage,warning,outside=observe()
   local current=child or c.child
   local wall=current and current.key=='WH14' and current.wall
   local info={pushes=pushes,damageCalls=frame.damageCalls,impactCalls=frame.impactCalls,
    attackStyledOutsideHazards=outside,bossTargetable=not e.invulnerable,actorHp=a.hp,actorX=a.x,
    wall=wall and {x=wall.x,gapTop=current.gap.top,gapBottom=current.gap.bottom,upper=current.gap.upper} or nil,
    chant=c.chant,brokenAt=c.brokenAt,child=c.child and c.child.key or nil,bossX=e.x,bossDir=e.dir,
    arrival=c.arrival}
   return child and child.t or c.t,hit,damage,warning,info
  end,function() return outcome end
 end
end
