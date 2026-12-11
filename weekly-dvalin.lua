return function(C)
 local dragon={}
 local resolve,avoid=C.resolveCast,C.aiAvoidTarget
 local crystalOpen,crystalClose=42,462
 local diveStart,diveEnd,diveWidth=72,102,520
 local teal,pale,purple,ink='#51ddda','#e3ffff','#c775f1','#223554'
 local function actorKey(s,a) return s.actorOwners and a or a.id end
 local function clamp(x,a,b) return math.max(a,math.min(b,x)) end
 local function zone(s,x)
  for i,p in ipairs(s.platforms) do if not p.weeklyStep and x>=p.x and x<=p.x+p.w then return i,p end end
  local best,d=nil,math.huge
  for i,p in ipairs(s.platforms) do if not p.weeklyStep and math.abs(x-p.x-p.w/2)<d then best,d=i,math.abs(x-p.x-p.w/2) end end
  return best,s.platforms[best]
 end
 local function active(s)
  local w,spec=C.currentWeeklyBoss(s)
  return w and spec.controller=='dvalin' and w or nil,spec
 end
 local function guarded(w)
  if not w.cast or w.guard<=0 then return false end
  local m,t=w.cast.move,w.cast.tick
  return m.kind=='bite' and t>=120 and t<192 or m.kind=='breath' and t>=72 and t<324
 end
 local function expose(w)
  return w.cast and w.cast.move.kind=='exposure' and w.cast.tick>=crystalOpen and w.cast.tick<crystalClose
 end
 -- A floor that stops being dangerous keeps an 18-tick fading crack (drawing only).
 local hazardFade=18
 local function endHazard(w)
  if w.hazard then w.hazardFade={zone=w.hazard.zone,ticks=hazardFade} end
  w.hazard=nil
 end
 local function removeParts(s)
  for i=#s.enemies,1,-1 do if s.enemies[i].weeklyPart then table.remove(s.enemies,i) end end
 end
 local function onStep(a,w,spec,y)
  return y~=nil and a.hp>0 and a.ground and math.abs(a.y-y)<3 and math.abs(a.x-w.crystalX)<spec.stepWidth/2+2
 end
 local function platforms(s,w,spec,padY)
  s.platforms={}
  for _,p in ipairs(spec.platforms) do s.platforms[#s.platforms+1]={x=p.x,y=p.y,w=p.w} end
  if padY then
   local old=w.padY
   if old and padY~=old then
    for _,a in ipairs(s.actors) do
     if onStep(a,w,spec,old) then
      a.y=padY;a.vy=0
     end
    end
   end
   s.platforms[#s.platforms+1]={x=w.crystalX-spec.stepWidth/2,y=padY,w=spec.stepWidth,weeklyStep=true}
  end
  w.padY=padY
 end
 function dragon.spawn(s,w,spec)
  w.visualTime=0
  w.guard,w.cycle,w.index,w.notice=spec.guard,0,1,spec.noticeTicks
  w.stage,w.pose,w.perch,w.crystalX='flight','hover',2,spec.platforms[2].x+spec.platforms[2].w/2+40
  w.projectiles,w.hazard,w.guardHits,w.breaks,w.falls={},nil,0,0,0
  w.crossings=setmetatable({},{__mode='k'})
  w.parts={}
  local receiver={id=spec.entity}
  local function contact(state,cast,part,mult,_,element)
   if not guarded(w) then return false end
   local amount=C.enemyHitDamage(state,cast,part,mult or cast.mult or 1,element or cast.element or 'physical')
   if amount<=0 then return false end
   local hit=w.resolving
   if not hit then return false end
   hit.amount=hit.amount+amount;hit.part=part;hit.cast=cast
   return true
  end
  for i,role in ipairs({'left-claw','right-claw','head'}) do
   local p={id=-spec.entity*10-i,weeklyPart=role,custom=true,noRewards=true,boss=true,
    hp=1,maxhp=1,sharedHealth=receiver,x=spec.center,y=spec.floorY,hitTop=spec.floorY-90,
    hitBottom=spec.floorY,level=spec.level,warning=0,respawn=math.huge,
    onCastContact=contact,acceptsCast=function()return guarded(w) end,underground=true}
   w.parts[i]=p
  end
  local crystal={id=-spec.entity*10-4,weeklyPart='crystal',custom=true,noRewards=true,boss=true,
   maxhp=spec.hp,
   x=w.crystalX,y=spec.crystalY,hitTop=spec.crystalY-spec.crystalHeight,hitBottom=spec.crystalY,
   level=spec.level,warning=0,respawn=math.huge,acceptsCast=function()return expose(w) end,underground=true}
  C.bindFieldPartner(w.primary,crystal);w.parts[4]=crystal
 end
 function dragon.attach(s,w,spec)
  removeParts(s)
  s.grappleNodes={};s.selectedGrapple=1
  for _,a in ipairs(s.actors)do a.grapple=nil end
  for _,p in ipairs(w.parts) do s.enemies[#s.enemies+1]=p end
  platforms(s,w,spec)
 end
 function dragon.cleanup(s,w,spec)
  removeParts(s);w.projectiles={};w.hazard=nil;w.hazardFade=nil;w.cast=nil;w.breakTail=nil
  for _,part in ipairs(w.parts)do part.underground=true end
  w.crossings=setmetatable({},{__mode='k'});w.stage=w.primary.hp<=0 and 'defeated' or 'flight'
  -- Story enter already installed the destination's platforms before calling cleanup.
  if s.story and s.story.node==spec.node then platforms(s,w,spec) end
  w.padY=nil
 end
 function C.resolveCast(s,cast)
  local w=active(s)
  if not w or w.waitUntil then return resolve(s,cast) end
  local previous=w.resolving;local hit={amount=0};w.resolving=hit
  local result=table.pack(resolve(s,cast));w.resolving=previous
  if hit.amount>0 and w.guard>0 and guarded(w) then
   local amount=math.min(w.guard,hit.amount);w.guard=w.guard-amount;w.guardHits=w.guardHits+1
   C.combatNumber(s,hit.part,'体勢 -'..amount,teal)
   C.combatEvent(s,'weekly_guard_hit',cast.id,w.primary.id,amount)
   if s.coop then C.coopContact(s,w.primary,cast.id) end
  end
  return table.unpack(result,1,result.n)
 end
 function dragon.share(w,actors)
  local c=w.cast
  if c then
   C.shareFieldHits(c.seen,actors)
   if c.lastBreath then C.shareFieldHits({c.lastBreath},actors) end
  end
  if w.hazard then C.shareFieldHits({w.hazard.hits},actors) end
 end
 local function nextCast(s,w,spec,id)
  if not id then
   local order=w.cycle==0 and spec.opening or (w.cycle==1 and spec.secondCycle or spec.rotation)
   id=order[w.index];w.index=w.index%#order+1
  end
  local m=spec.moves[id]
  w.cast={move=m,tick=0,seen={{},{},{}},bolts={},dir=1}
  if m.kind=='exposure' then w.cast.startingHp=w.primary.hp end
  w.stage=m.kind=='exposure' and 'guard-break' or 'flight'
 end
 local function target(s)
  local a=s.actors[s.active]
  if a.hp>0 then return a end
  for _,a in ipairs(s.actors) do if a.hp>0 then return a end end
 end
 local function lock(s,w,spec,c,a)
  local i,p=zone(s,a and a.x or spec.center)
  c.zone=i;c.left,c.right=p.x,p.x+p.w;c.center=p.x+p.w/2
  c.dir=(a and a.x or spec.center)<spec.center and -1 or 1
  if c.move.kind=='bite' or c.move.kind=='breath' then
   w.perch=i;w.crystalX=clamp(c.center+40,p.x+spec.stepWidth/2+8,p.x+p.w-spec.stepWidth/2-8)
   c.left,c.right=c.center-112,c.center+112
   c.biteLeft,c.biteRight=c.dir<0 and c.left or c.center,c.dir<0 and c.center or c.right
  elseif c.move.kind=='dive' then
   c.left,c.right=p.x+10,p.x+p.w-10
  elseif c.move.kind=='bolts' then
   c.targets={clamp((a and a.x or c.center)-38,p.x+20,p.x+p.w-20),clamp((a and a.x or c.center)+38,p.x+20,p.x+p.w-20)}
  elseif c.move.kind=='rain' then
   c.points={}
   for n,offset in ipairs({-64,0,64}) do c.points[n]=clamp((a and a.x or c.center)+offset,p.x+28,p.x+p.w-28) end
  elseif c.move.kind=='floor' then
   endHazard(w) -- One hazard at a time, with a fresh warning before replacement.
  end
 end
 local function updateParts(w,spec)
  local p=spec.platforms[w.perch];local center=p.x+p.w/2
  local available=guarded(w)
  for i,part in ipairs(w.parts) do
   if i<4 then
    part.x=center+(i==1 and -65 or i==2 and 65 or 0)
    part.y=i==3 and spec.floorY-32 or spec.floorY
    part.hitTop=part.y-(i==3 and 48 or 90);part.hitBottom=part.y
    part.underground=not available or i==3 and w.cast.move.kind~='bite'
   else
    part.x=w.crystalX;part.y=spec.crystalY
    part.underground=not expose(w)
   end
  end
 end
 function dragon.prepare(s,w,spec,_,dt)
  w.visualTime=w.visualTime+dt
  if w.phase=='available' then w.phase='notice' end
  local n=math.max(1,math.floor(dt*60+.5))
  if w.phase=='notice' then w.notice=w.notice-n;if w.notice<=0 then w.phase='combat' end;return end
  if w.breakTail then w.breakTail.ticks=w.breakTail.ticks-n;if w.breakTail.ticks<=0 then w.breakTail=nil end end
  if not w.cast then nextCast(s,w,spec) end
  local c=w.cast;c.tick=c.tick+n;local m,t=c.move,c.tick
  if t==m.lock then lock(s,w,spec,c,target(s)) end
  w.pose=({dive='glide',bite='perch',breath='breath',bolts='hover',floor='roar',giant='roar',rain='hover',exposure='down'})[m.kind]
  if m.kind=='exposure' then
   w.stage=t<crystalOpen and 'guard-break' or t<crystalClose and 'exposed' or 'takeoff'
   local y=t<crystalClose and spec.stepY or spec.stepY+(spec.floorY-spec.stepY)*clamp((t-crystalClose)/72,0,1)
   platforms(s,w,spec,y)
  else w.stage=guarded(w) and 'perch' or 'flight' end
  updateParts(w,spec)
 end
 local function breathBounds(c)
  local x=c.beamX or (c.dir<0 and c.right or c.left)
  return x-38,x+38,390,480
 end
 local function area(s,w,seen,left,right,top,damage,bottom)
  C.hitFieldArea(s,{id=w.primary.id,owner=w.primary,damageSkill=w.cast.move.id,y=bottom or 480,damageElement='anemo'},seen,left,right,top,damage,bottom)
 end
 local function projectile(s,w,c,index,spawn,impact,x,damage)
  local t=c.tick
  if t<spawn or t>=impact+1 or c.bolts[index] and c.bolts[index].ended then return end
  local p=c.bolts[index]
  if not p then p={x=480+(index%2==0 and 20 or -20),y=210,seen=c.seen[math.ceil(index/2)]};c.bolts[index]=p end
  local q=clamp((t-spawn+1)/(impact-spawn),0,1)
  local nx=(480+(index%2==0 and 20 or -20))*(1-q)+x*q;local ny=210*(1-q)+450*q
  -- One accepted hit per actor per pair; the drawn orb and its swept collision share a path.
  for _,a in ipairs(s.actors) do
   local key=actorKey(s,a)
   if a.hp>0 and not p.seen[key] then
    local dx,dy=nx-p.x,ny-p.y;local length=dx*dx+dy*dy
    local centerY=a.y-25
    local u=length>0 and clamp(((a.x-p.x)*dx+(centerY-p.y)*dy)/length,0,1) or 0
    local px,py=p.x+u*dx,p.y+u*dy
    if math.abs(px-a.x)<20 and py>a.y-62 and py<a.y+12 then
     p.seen[key]=true;C.damageActor(s.actorOwners and s.actorOwners[a] or s,a,damage,{id=w.primary.id,x=px,y=py+30,damageElement='anemo'},true,true,c.move.id)
    end
   end
  end
  -- Keep this tick's swept segment for the drawing; the final tick is drawn too.
  p.fromX,p.fromY,p.lastTick=p.x,p.y,t
  p.x,p.y=nx,ny;if t>=impact then p.ended=true end
 end
 local function hazards(s,w,spec)
  local fade=w.hazardFade
  if fade then fade.ticks=fade.ticks-1;if fade.ticks<=0 then w.hazardFade=nil end end
  local h=w.hazard
  if not h then return end
  -- live: the floor was tested on this tick. The drawing turns solid only then.
  h.live=false
  if w.cast and w.cast.move.kind=='exposure' then return end
  if h.warning>0 then h.warning=h.warning-1;return end
  if h.remaining<=0 then endHazard(w);return end
  h.remaining=h.remaining-1;h.live=true
  local p=spec.platforms[h.zone]
  for _,a in ipairs(s.actors) do
   local key=actorKey(s,a)
   if a.hp>0 and a.ground and math.abs(a.y-spec.floorY)<4 and a.x>=p.x and a.x<=p.x+p.w
    and s.t+1e-8>=(h.hits[key] or 0) then
    h.hits[key]=s.t+1;C.damageActor(s.actorOwners and s.actorOwners[a] or s,a,spec.floorDamage,{id=w.primary.id,damageElement='anemo'},false,true,h.sourceSkill)
   end
  end
 end
 function dragon.finish(s,w,spec)
  if w.phase~='combat' or not w.cast then return end
  if w.guard<=0 and w.cast.move.kind~='exposure' then
   local tail={}
   for _,p in ipairs(w.projectiles) do tail[#tail+1]={x=p.x,y=p.y,r=p.r or 12} end
   for _,ball in pairs(w.cast.bolts or {}) do if not ball.ended then tail[#tail+1]={x=ball.x,y=ball.y,r=14} end end
   if w.cast.beamX then tail[#tail+1]={x=w.cast.beamX,y=440,r=22}
   elseif #tail==0 and w.cast.center then tail[#tail+1]={x=w.cast.center,y=430,r=18} end
   w.breakTail=#tail>0 and {ticks=12,items=tail} or nil
   w.projectiles={};w.breaks=w.breaks+1
   if w.hazard then w.hazard.warning=60 end
   nextCast(s,w,spec,'WD08');updateParts(w,spec);return
  end
  local c=w.cast;local m,t=c.move,c.tick
  if m.kind=='dive' and t>=diveStart and t<diveEnd then
   local q=(t-diveStart)/(diveEnd-diveStart);local x=c.dir<0 and c.right-(c.right-c.left)*q or c.left+(c.right-c.left)*q
   c.diveX=x
   C.hitFieldCapsule(s,{id=w.primary.id,owner=w.primary,damageSkill=w.cast.move.id,damageElement='anemo'},c.seen[1],x-18,x+18,450,28,m.damage)
  elseif m.kind=='bite' and t>=90 and t<102 then area(s,w,c.seen[1],c.biteLeft,c.biteRight,410,m.damage)
  elseif m.kind=='breath' and t>=90 and t<234 then
   local q=(t-90)/144;local x=c.dir<0 and c.right-(c.right-c.left)*q or c.left+(c.right-c.left)*q
   c.beamX=x
   local seen={}
   for _,a in ipairs(s.actors) do
    local key=actorKey(s,a)
    if c.lastBreath and s.t<(c.lastBreath[key] or 0) then seen[key]=true end
   end
   local hp={};for i,a in ipairs(s.actors)do hp[i]=a.hp end
   local left,right,top,bottom=breathBounds(c)
   area(s,w,seen,left,right,top,m.damage,bottom)
   c.lastBreath=c.lastBreath or {}
   for i,a in ipairs(s.actors)do if a.hp<hp[i] then c.lastBreath[actorKey(s,a)]=s.t+.5 end end
  elseif m.kind=='bolts' and c.targets then
   for i=1,4 do projectile(s,w,c,i,i<=2 and 72 or 108,i<=2 and 132 or 168,c.targets[(i-1)%2+1],m.damage) end
  elseif m.kind=='floor' and t==180 then
   w.hazard={sourceSkill=m.id,zone=c.zone,warning=0,remaining=600,hits={}}
  elseif m.kind=='giant' and t>=180 and t<192 then area(s,w,c.seen[1],c.left,c.right,390,m.damage)
  elseif m.kind=='rain' and c.points then
   for i,time in ipairs({120,150,180}) do if t>=time and t<time+12 then area(s,w,c.seen[i],c.points[i]-25,c.points[i]+25,390,m.damage) end end
  end
  hazards(s,w,spec)
  if t>=m.total then
   if m.kind=='exposure' then
    w.cycle=w.cycle+1;w.guard=spec.guard;w.index=1;platforms(s,w,spec)
    if w.hazard then w.hazard.warning=60 end
   end
   w.cast=nil;w.pose='hover'
  end
 end
 function dragon.afterStep(s,w,spec)
  for _,a in ipairs(s.actors) do
   if a.hp>0 and a.y>560 then
    local _,p=zone(s,a.x);a.x=clamp(a.x,p.x+22,p.x+p.w-22);a.y=p.y;a.vy=0;a.ground=true
    w.falls=w.falls+1
    w.crossings[a]=nil
    if not w.waitUntil then C.damageActor(s,a,spec.fallDamage,{id=w.primary.id,damageElement='anemo'},false,true,'fall')end
   end
  end
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=active(s)
  if not w then return avoid and avoid(s,a) end
  local crossing=w.crossings[a]
  if crossing then
   if a.ground and a.x>=crossing.left and a.x<=crossing.right then w.crossings[a]=nil
   else return crossing.x end
  end
  local destination
  if expose(w) then
   if math.abs(a.x-w.crystalX)>22 or a.y>spec.stepY+3 then destination=w.crystalX end
   if a.ground and a.y>spec.stepY+3 and math.abs(a.x-w.crystalX)<120 then a.buffer=.1 end
  elseif w.hazard and w.hazard.warning<55 then
   local i=zone(s,a.x)
   if i==w.hazard.zone then
    local nextZone=i==1 and 2 or i-1;local p=spec.platforms[nextZone];destination=p.x+p.w/2
   end
  end
  if not destination and guarded(w) then
   local p=spec.platforms[w.perch];local c=w.cast
   destination=p.x+p.w/2+(c.move.kind=='breath' and (c.dir or 1)*72 or 65)
   if math.abs(a.x-destination)<22 then destination=nil end
  end
  if not destination and not expose(w) then
   local leader=s.actors[s.active]
   if math.abs(leader.x-a.x)>75 then destination=leader.x end
  end
  if destination then
   local dir=destination>a.x and 1 or -1
   for i,p in ipairs(spec.platforms)do
    if a.ground and a.x>=p.x and a.x<=p.x+p.w then
     local edge=dir>0 and p.x+p.w or p.x
     local nextFloor=spec.platforms[i+dir]
     if nextFloor and math.abs(a.x-edge)<55 and (destination-edge)*dir>25 then
      a.buffer=.1
      w.crossings[a]={x=clamp(destination,nextFloor.x+22,nextFloor.x+nextFloor.w-22),left=nextFloor.x,right=nextFloor.x+nextFloor.w}
     end
    end
   end
   return destination
  end
  return avoid and avoid(s,a)
 end
 local function breathForecast(f,c,t,s,center,draw)
  if t<1 or c.left then return end
  local actor=s.actors[s.active]
  if not actor or actor.hp<=0 then
   actor=nil
   for _,a in ipairs(s.actors) do if a.hp>0 then actor=a;break end end
  end
  if not actor then return end
  local floor,best=nil,math.huge
  for _,p in ipairs(s.platforms) do
   local d=math.abs(actor.x-(p.x+p.w/2))
   if not p.weeklyStep and d<best then floor,best=p,d end
  end
  if not floor then return end
  local side=actor.x<center and 1 or -1
  local x=floor.x+floor.w/2+side*112
  -- Open green brackets forecast the first landing before the target locks.
  for _,sign in ipairs({-1,1}) do
   local edge=x+sign*38
   draw(f,sign<0 and edge or edge-4,465,4,15,'#82e7b4')
   draw(f,sign<0 and edge or edge-14,476,14,4,'#82e7b4')
  end
 end
 -- Sheet 12 breath art begin
 local breathArt={
  rise={
   start={'0000100022210000','0023321231000000','3210123322101110','1322223202321001','0022322332100000'},
   narrow={'000000000011110001222210000000000000111000001223322100000','000000233333100122221000000000000122210001233333210000000','000002333320001232110001100000001221010133333320000013321','001233333333333310013333332100000012202333333310000122221','023210012333331012333333331000012331122212233333322223300','100000123333201333333333333333333201000000123333333331000','000000221100233210000123333333320000000001233333322100000','000000000001000000000000011110000000000123332210000000000'},
  },
  emit={
   start={'0000112113332100','0013331233200000','1231233333210100','3200023321232221','0333333223320000','0002223332222000'},
   narrow={'00000012222012221100001221002333332000','00013333300122210000133200233333100010','00233333333320112222100013333330002331','03322333333113333333101233333333322232','11233333321333333333333322123333333310','11001121013332223333332100013333332000','00000121232101133333332000133322101100','00012333332000001222100023333212221000'},
   fall={'0000110121000000','0000022013310000','0000002311331000','0000000330333100','0000000133333310','0021000133333330','0230000133333332','0331000233333333','2332112333333333','2333333333333333','1333333333333333','0233333333333333','0023333333212332','0013333332000330','0003333330000210','0003333331000000','0023333332000000','0032023332000000','0010033321020000','0000133301120000','1101333212320000','2223333213320000','2233333100200000','2233333000000000','0233330000000000','0013320000000000','0003311100000000','0002311320000000','0000321330000000','0000021130000000'},
  },
  decay={
   start={'0001110022110000','0133321221000000','3210123321001221','1322222101210000','0022212222100000'},
   narrow={'000000000001111000000011111000000000000111000012222222100000000000','000000122222211000012332233221000000122210012223333220000000000001','000012233322000001211122233311000001111002332222233232000000000120','012222222332000001100000123300000000001221100000012333322111223100','121000000123322221000000002320000000001010000000123333323322221000','000000012333222100000001122332211111222100000000001122222222100000','000000000000000000000000123333323333220000000000000000000000000000','000000000000000000000000000122222221000000000000000000000000000000'},
  },
  mark={
   omen={'00000000000000012211000000000000000000','00000000122210122000000000012210000000','00000012222000210001222210122222100000','00000110120000000000012222210000000000','00000101100000000000000121000000000200','01100000000000000002000000000000000120','12000000000000000013200000000000000122','22000011100000000122210000000000000222','22001222000000000002000000000000111222','11112221000000000001000000010001212212','00012221000000000000000000220022222010','00012222001210000000000112200112221000','00001201210222210000000000000022200000','00000000000012221000000000001221000000','00000000000012222211100000111000000000'},
   active={'00000000002333321000000002222100000000','00000000233332000012221000333321000000','00000002101321001333331012333320000000','00011000023322112111123332211222001100','00230000131000000000002332100000000320','03310001100000000002000000000000000231','23320132000000000023100000000000000333','33311330000000000233210000110000120333','33313330022100000013000000030001313333','22223331230000000001000000230013333312','01033333330001000000000002311333333000','00023323332102321000001333333323331000','00003311233333333321000111033123310000','00000121000112332000000001210232000000','00000000000001233332110000001000000000'},
   fade={'00000000122100000000000001221000000000','00000012320000221100000000222210000000','00000011200001100000000001231000000000','00000002000000000000012222112000000000','00000000000000000000001210000000000100','01100000000000000011000000000000000020','12000000000000000022000000000000000022','23000000000000000222200000000000000022','22100002000000000012000000010000010021','10000002000000000001000000021000120100','00000103200000000000000001220012310000','00000222322110000000000000000122210000','00000123311100000000000000000002200000','00000001110000001100000000000010000000','00000000000000012322100000000000000000'},
  },
 }
 -- Sheet 12 breath art end
 local function breathCue(f,c,t,mouthX,mouthY,draw)
  if not c.left or t>=234 then return end
  local x=c.beamX or (c.dir<0 and c.right or c.left)
  local active=t>=90
  local ink=active and '#49ff89' or '#a6ffb1'
  -- Only the thin dotted guide reaches outside the target, and only during the tell.
  if not active then
   for i=0,5 do
    local q=i/6
    draw(f,mouthX+(x-mouthX)*q-3,mouthY+(465-mouthY)*q-3,6,6,ink)
   end
  end
  -- Four corners cover the true width and height. The landing chevrons stay inside.
  for side=-1,1,2 do
   local edge=x+side*38
   local left=side<0 and edge or edge-4
   local cap=side<0 and edge or edge-13
   draw(f,left,390,4,16,ink)
   draw(f,cap,390,13,4,ink)
   draw(f,left,464,4,16,ink)
   draw(f,cap,476,13,4,ink)
   for i=0,2 do
    draw(f,x+side*(8+5*i)-3,471-i*4,6,5,ink)
   end
  end
  if active then
   draw(f,x-3,450,6,25,'#cdffe2')
   draw(f,x-10,461,20,5,'#cdffe2')
  end
 end
 local function rect(f,x,y,w,h,color)f.draws[#f.draws+1]={kind='rect',x=x,y=y,w=w,h=h,color=color}end
 local function text(f,x,y,label,color,size)f.draws[#f.draws+1]={kind='text',x=x,y=y,text=label,color=color,size=size or 12}end
 local hurt,warn=teal..'44',pale..'22'
 -- Omens come before the lock or the tell and stay faint; afterglows follow the last hit tick
 -- and fade out. Neither is drawn in the attack colour, and neither changes any hit.
 local omenInk,fadeTeal,fadePurple=pale..'59','#8ee8e4','#dcaaf6'
 local breathInk={rise={'#c9f7e2','#9bf0cb','#5fe3b0'},emit={'#b5fbd9','#4fe8ae','#12c98d'}}
 local decayInk={'#c4f5df','#8de9c4','#58d6a8'}
 local breathFade,boltFade,giantFade,rainFade=18,12,18,18
 local function faded(base,q) return base..string.format('%02x',clamp(math.floor(200*q+.5),1,200)) end
 dragon.vfxInks={omen={[omenInk]=true,['#82e7b4']=true},fade={[fadeTeal]=true,[fadePurple]=true}}
 for _,ink in ipairs(breathInk.rise) do dragon.vfxInks.omen[ink]=true end
 for _,ink in ipairs(decayInk) do dragon.vfxInks.fade[ink]=true end
 -- Paints sheet rows on a 2 px grid; flip mirrors them, clipLeft/clipRight cut a repeated tile.
 local function paintRows(f,rows,left,top,inks,flip,clipLeft,clipRight)
  local n=#rows[1]
  for iy,row in ipairs(rows) do
   local ix=1
   while ix<=n do
    local ink=row:sub(ix,ix);local last=ix+1
    while last<=n and row:sub(last,last)==ink do last=last+1 end
    if ink~='0' then
     local a,b=ix-1,last-1
     if flip then a,b=n-b,n-a end
     local x0,x1=left+a*2,left+b*2
     if clipLeft then x0=math.max(x0,clipLeft) end
     if clipRight then x1=math.min(x1,clipRight) end
     if x1>x0 then rect(f,x0,top+(iy-1)*2,x1-x0,2,inks[tonumber(ink)]) end
    end
    ix=last
   end
  end
 end
 -- WD03 from sheet 12. Tell [48,90): the mouth lights and a faint mark sits at the locked landing;
 -- the breath rises from t84. Active [90,234): mouth, a 16 px breath to the box, the falling column
 -- and the dense mark; the whole floor end stays inside the 76 x 90 hit box. The breath always runs
 -- from the mouth toward the box; when the sweep lands behind the head it crosses under the body.
 -- Afterglow [234,252): the breath is drawn back toward the mouth and fades.
 local function drawBreathArt(f,c,t,mouthX,mouthY)
  if not c.left or t<c.move.lock or t>=234+breathFade then return end
  local x=c.beamX or (c.dir<0 and c.right or c.left)
  local art,inks,mark,reach
  -- Only the floor end inside the hit box is bright. The mouth piece and the breath that
  -- crosses to the box lie outside the hit, so they keep the faint omen ink (about 35%)
  -- even while the box is active, and fade from that level in the afterglow.
  local outside={omenInk,omenInk,omenInk}
  if t<90 then art,inks,mark,reach=breathArt.rise,breathInk.rise,'omen',clamp((t-83)/6,0,1)
  elseif t<234 then art,inks,mark,reach=breathArt.emit,breathInk.emit,'active',1
  else
   local q=(234+breathFade-t)/breathFade
   art,mark,reach=breathArt.decay,'fade',q
   inks={faded(decayInk[1],q),faded(decayInk[2],q),faded(decayInk[3],q)}
   local a=string.format('%02x',clamp(math.floor(0x59*q+.5),1,0x59))
   outside={decayInk[1]..a,decayInk[2]..a,decayInk[3]..a}
  end
  paintRows(f,breathArt.mark[mark],x-38,450,inks)
  if art.fall then paintRows(f,art.fall,x-16,390,inks) end
  local left=x<mouthX
  local start=art.start;local sw=#start[1]*2
  paintRows(f,start,left and mouthX-sw or mouthX,mouthY-#start,outside,left)
  -- The repeated breath runs from the end of the mouth piece to the near side of the box.
  local from=mouthX+(left and -sw or sw)
  local edge=x+(left and 38 or -38)
  local to=from+(edge-from)*reach
  if left and to<from or not left and to>from then
   local tile=art.narrow;local tw=#tile[1]*2
   local lo,hi=math.min(from,to),math.max(from,to)
   for k=0,math.ceil((hi-lo)/tw)-1 do
    local tl=left and from-(k+1)*tw or from+k*tw
    paintRows(f,tile,tl,mouthY-8,outside,left,lo,hi)
   end
  end
 end
 local function forecastFloor(s,spec)
  local a=s.actors[s.active]
  if not a or a.hp<=0 then
   a=nil
   for _,b in ipairs(s.actors) do if b.hp>0 then a=b;break end end
  end
  local x=a and a.x or spec.center
  local _,p=zone(s,x)
  return x,p
 end
 -- WD04-WD07 omens and afterglows (DVALIN.md WD04-WD07).
 local function moveVfx(layer,s,w,spec,c,mode,profile)
  local m,t=c.move,c.tick
  if m.kind=='bolts' then
   -- Two lights gather at the chest until their pair leaves (t72, t108). Before the lock (t54)
   -- faint dotted lines follow the paths the lock would choose.
   if t<108 then
    local r=math.floor(3+6*clamp(t/m.lock,0,1)+.5)
    for _,dx in ipairs({-20,20}) do rect(layer,480+dx-r,210-r,r*2,r*2,omenInk) end
   end
   if t<m.lock then
    local x,p=forecastFloor(s,spec)
    for i,dx in ipairs({-20,20}) do
     local goal=clamp(x+(i==1 and -38 or 38),p.x+20,p.x+p.w-20)
     for n=2,10,2 do local q=n/10;rect(layer,480+dx+(goal-480-dx)*q-1,210+240*q-1,2,2,omenInk) end
    end
   end
   -- Each pair's landing fades for 12 ticks after its last hit tick (132, 168): gone at t180.
   if c.targets then
    for _,impact in ipairs({132,168}) do
     local age=t-impact
     if age>=1 and age<=boltFade then
      local q=(boltFade+1-age)/boltFade;local ink=faded(fadeTeal,q)
      for _,x in ipairs(c.targets) do
       local r=math.floor(10+10*(1-q)+.5)
       rect(layer,x-r,474,r*2,4,ink);rect(layer,x-3,462-math.floor(8*(1-q)+.5),6,6,ink)
      end
     end
    end
   end
  elseif m.kind=='floor' and t<m.lock then
   -- Rising before the floor is chosen: wind rings widen above the body, over no floor.
   for i=0,2 do
    local k=((t+i*20)%60)/60;local half=math.floor(30+70*k+.5)
    rect(layer,spec.center-half,math.floor(270-60*k+.5),half*2,2,omenInk)
   end
  elseif m.kind=='giant' then
   if t<120 then
    -- The light grows in front of the mouth to the 90 px orb thrown at t120, drifting over the
    -- locked platform after t60; from the lock two edges spread from its centre to its ends.
    local gx=spec.center
    if c.center then gx=gx+(c.center-gx)*clamp((t-m.lock)/(120-m.lock),0,1) end
    local size=math.floor(90*clamp(t/120,0,1)+.5)
    local l,top,side=gx-size/2-4,206-size,size+8
    rect(layer,l,top,side,2,omenInk);rect(layer,l,top+side-2,side,2,omenInk)
    rect(layer,l,top+2,2,side-4,omenInk);rect(layer,l+side-2,top+2,2,side-4,omenInk)
    if size>=12 then C.drawDvalinWeeklyArt(layer,gx,210,"orb",size,mode,profile,false) end
    if c.left and t>=m.lock then
     local k=clamp((t-m.lock)/(120-m.lock),0,1)
     for _,edge in ipairs({c.left,c.right}) do rect(layer,c.center+(edge-c.center)*k-1,390,2,90,omenInk) end
    end
   elseif c.left and t>=192 and t<192+giantFade then
    -- The outer ring unravels outward for 18 ticks (t192-210).
    local q=(192+giantFade-t)/giantFade;local ink=faded(fadeTeal,q)
    local half=(c.right-c.left)/2
    for i=-3,3 do
     local x=c.center+i*half/3*(1+.35*(1-q))
     rect(layer,x-8,474-math.floor(10*(1-q)*math.abs(i)/3+.5),16,3,ink)
    end
   end
  elseif m.kind=='rain' then
   if t<m.lock then
    -- A vortex overhead and three thin lines toward the points the lock would choose.
    local x,p=forecastFloor(s,spec)
    for i=0,2 do
     local half=24+14*i;local dx=math.floor(6*math.sin(t/8+i*2)+.5)
     rect(layer,spec.center-half+dx,150+6*i,half*2,2,omenInk)
    end
    for _,off in ipairs({-64,0,64}) do
     local goal=clamp(x+off,p.x+28,p.x+p.w-28)
     for n=1,11 do local q=n/12;rect(layer,spec.center+(goal-spec.center)*q-1,168+300*q-1,2,2,omenInk) end
    end
   elseif c.points then
    -- Each drop leaves an 18-tick afterglow after its 12 hit ticks.
    for i,x in ipairs(c.points) do
     local age=t-(90+i*30+12)
     if age>=0 and age<rainFade then
      local q=(rainFade-age)/rainFade;local ink=faded(fadeTeal,q)
      local half=math.floor(25-12*(1-q)+.5)
      rect(layer,x-half,474,half*2,4,ink);rect(layer,x-2,474-math.floor(30*q+.5),4,math.floor(30*q+.5),ink)
     end
    end
   end
  end
 end
 -- Pixels whose centre lies inside the capsule tested by C.hitFieldCapsule
 -- (segment left..right at height y). Equal neighbouring rows share a rectangle.
 local function capsuleFill(f,left,right,y,radius,color)
  local run
  for py=math.floor(y-radius),math.ceil(y+radius)-1 do
   local dy=py+.5-y
   local half=radius*radius-dy*dy
   if half>0 then
    half=math.sqrt(half)
    local first,ending=math.floor(left-half-.5)+1,math.ceil(right+half-.5)
    if ending<=first then run=nil
    elseif run and run.first==first and run.ending==ending then run.draw.h=run.draw.h+1
    else
     rect(f,first,py,ending-first,1,color)
     run={first=first,ending=ending,draw=f.draws[#f.draws]}
    end
   end
  end
 end
 -- Pixels a wind bolt covers while it moves (x0,y0)-(x1,y1) on one tick. A pixel
 -- belongs to the bolt when every 20 x 50 body touching it is hit by projectile()'s
 -- test, which holds exactly when the four bodies touching it by a corner are hit.
 local function boltFill(f,x0,y0,x1,y1,color)
  local dx,dy=x1-x0,y1-y0
  local length=dx*dx+dy*dy
  -- projectile()'s test for a body centred on (cx,cy).
  local function struck(cx,cy)
   local u=length>0 and clamp(((cx-x0)*dx+(cy-y0)*dy)/length,0,1) or 0
   local px,py=x0+u*dx,y0+u*dy
   return math.abs(px-cx)<20 and py>cy-37 and py<cy+37
  end
  local function inside(px,py)
   local x,y=px+.5,py+.5
   return struck(x-10,y-25) and struck(x+10,y-25) and struck(x-10,y+25) and struck(x+10,y+25)
  end
  local first,ending=math.floor(math.min(x0,x1)-10)-1,math.ceil(math.max(x0,x1)+10)+1
  local run
  for py=math.floor(math.min(y0,y1)-12)-1,math.ceil(math.max(y0,y1)+12)+1 do
   local left,right=first,ending
   while left<=right and not inside(left,py) do left=left+1 end
   while right>=left and not inside(right,py) do right=right-1 end
   if left>right then run=nil
   elseif run and run.left==left and run.right==right then run.draw.h=run.draw.h+1
   else
    rect(f,left,py,right-left+1,1,color)
    run={left=left,right=right,draw=f.draws[#f.draws]}
   end
  end
 end
 local function orb(f,x,y,size,mode,profile)
  C.drawDvalinWeeklyArt(f,x,y,'orb',size,mode,profile,false)
 end
 -- WD06 uses the original front-facing roar. Open both outer wings during
 -- the lock, tip the breast and jaw into the launch, then let the primaries recoil.
 local function giantOrbPose(t)
  local function ease(k)
   local a=math.max(0,math.min(1,k))
   return a*a*(3-2*a)
  end
  local inhale=ease((t-20)/40)*(1-ease((t-98)/22))
  local thrust=ease((t-98)/22)*(1-ease((t-122)/26))
  local recoil=ease((t-121)/15)*(1-ease((t-147)/33))
  local settle=ease((t-164)/16)*(1-ease((t-181)/37))
  return function(u,v)
   local side=2*u-1
   local wing=ease((math.abs(side)-.20)/.72)*(1-ease((v-.35)/.37))
   local chest=(1-ease(math.abs(side)/.57))*(1-ease((v-.30)/.48))
   local tail=ease((v-.63)/.30)
   return side*wing*(13*inhale-18*thrust+7*recoil)+chest*(-6*thrust+3*recoil)+tail*5*settle,
    wing*(-14*inhale+19*thrust-8*recoil)+chest*(-8*inhale+18*thrust-7*recoil+4*settle)
  end
 end
 function dragon.observe(f,s,w,spec,mode,profile)
  local c=w.cast;local p=spec.platforms[w.perch];local center=p.x+p.w/2
  local b=f.weeklyBoss;b.stage=w.stage;b.guard=w.guard;b.maxGuard=spec.guard;b.guardHits=w.guardHits
  b.cycle=w.cycle;b.breaks=w.breaks;b.move=c and c.move.id;b.tick=c and c.tick;b.exposed=not not expose(w)
  b.crystal={x=w.crystalX,y=spec.crystalY,active=b.exposed};b.falls=w.falls
  if c and c.startingHp then
   b.crystal.damage=c.startingHp-w.primary.hp
   if c.tick<crystalClose then
    local a=s.actors[s.active]
    b.crystal.onStep=onStep(a,w,spec,w.padY)
    local dx=w.crystalX-a.x
    if math.abs(dx)>spec.stepWidth/2 then b.crystal.direction=dx>0 and 'right' or 'left' end
    if b.exposed then b.crystal.remaining=crystalClose-c.tick
    else b.crystal.opensIn=crystalOpen-c.tick end
   end
  end
  b.padY=w.padY
  if c and c.zone then b.attack={zone=c.zone,left=c.left,right=c.right,center=c.center,dir=c.dir,
   biteLeft=c.biteLeft,biteRight=c.biteRight,targets=c.targets,points=c.points}end
  b.parts={};for _,part in ipairs(w.parts)do if not part.underground then b.parts[#b.parts+1]={id=part.id,role=part.weeklyPart,x=part.x,y=part.y} end end
  if w.hazard then b.hazard={zone=w.hazard.zone,warning=w.hazard.warning,remaining=w.hazard.remaining,paused=c and c.move.kind=='exposure'}end
  b.label=w.phase=='respawn' and '浄化・再挑戦待ち' or b.exposed and '首の結晶へ・踏み場へ通常ジャンプ' or
   w.stage=='takeoff' and '起き上がる・足元へゆっくり降りる' or guarded(w) and '前脚を攻撃して体勢を崩す' or c and c.move.title or '空を舞っている'
  if w.primary.hp<=0 then return end
  local layer={draws={},rectIndex=f.rectIndex,rectBatches=f.rectBatches}
  local foreground={draws={},rectIndex=f.rectIndex,rectBatches=f.rectBatches}
  local bodyX,bodyY,bodyH,flip=spec.center,spec.floorY-spec.openingPose.hover,spec.artHeight,false
  local pose=w.pose
  if c and (c.move.kind=='bite' or c.move.kind=='breath') then
   flip=(c.dir or -1)>0
   bodyX,bodyY,bodyH=center+(flip and -32 or 32),c.move.kind=='bite' and 506 or 500,231
   pose=c.move.kind=='bite' and 'perch-body' or 'breath-body'
  end
  local ease=C.stygianEase
  local settle,rise=0,0
  if pose=='down' then
   settle=ease(c.tick/crystalOpen)
   rise=ease((c.tick-402)/(c.move.total-402))
   bodyX,bodyY,bodyH=w.crystalX,471+41*settle-143*rise,125
  elseif pose=='glide' then
   local glide=C.dvalinWeeklyArt.glide
   bodyH=diveWidth*glide.box[4]/glide.box[3]
   if c.left then
    local t=c.tick
    local first,last=c.dir<0 and c.right or c.left,c.dir<0 and c.left or c.right
    local enter=ease((t-c.move.lock)/(diveStart-c.move.lock))
    local leave=ease((t-diveEnd)/29)
    if t<diveStart then bodyX=bodyX+(first-bodyX)*enter
    elseif t<diveEnd then bodyX=first+(last-first)*(t-diveStart)/(diveEnd-diveStart)
    else bodyX=last+(bodyX-last)*leave end
    bodyY=bodyY+(490-bodyY)*enter*(1-leave)
    flip=c.dir>0
   end
  end
  if pose=='hover' then bodyY=bodyY+math.floor(3*math.sin(w.visualTime*3)+.5) end
  local inhale,exhale,sweep=0,0,0
  if pose=='breath-body' then
   local t=c.tick
   inhale=ease((t-42)/36)*(1-ease((t-81)/12))
   exhale=ease((t-84)/12)*(1-ease((t-232)/25))
   sweep=ease((t-90)/144)
  end
  if inhale+exhale>0 then
   local function breathe(u,v)
    local above=1-v
    local wing=ease((u-.32)/.50)*above
    local neck=(1-ease((u-.15)/.43))*above
    return (9*inhale-7*exhale)*wing+(7*inhale-12*exhale)*neck,
     (-16*inhale+11*exhale)*wing+(-7*inhale+8*exhale)*neck
   end
   C.drawBossPose(layer,C.dvalinWeeklyArt[pose],bodyX,bodyY,bodyH,mode,profile,breathe,nil,3,flip)
  elseif pose=='glide' or pose=='down' or pose=='hover' and w.visualTime>0 then
   local beat=math.sin(w.visualTime*(pose=='glide' and 9 or 6))
   local function flightPose(u,v)
    local wing=pose=='hover' and math.abs(2*u-1)^2 or math.max(0,2*u-.6)^2*.5
    if pose=='down' then
     local neck=ease((.62-u)/.62)
     return (8*settle-6*rise)*neck*(1-v),(18*settle-28*rise)*neck*(1-v)^.8
    end
    return 0,beat*wing*(1-v)*(pose=='glide' and 12 or 15)
   end
   C.drawBossPose(layer,C.dvalinWeeklyArt[pose],bodyX,bodyY,bodyH,mode,profile,flightPose,nil,6,flip)
  elseif c and c.move.kind=='giant' then
   C.drawBossPose(layer,C.dvalinWeeklyArt[pose],bodyX,bodyY,bodyH,mode,profile,giantOrbPose(c.tick),nil,5,flip)
  else
   C.drawDvalinWeeklyArt(layer,bodyX,bodyY,pose,bodyH,mode,profile,flip)
  end
  if c then
   local m,t=c.move,c.tick
   if m.kind=='bite' or m.kind=='breath' then
    for i=1,2 do
     local part=w.parts[i];C.drawDvalinWeeklyArt(layer,part.x,part.y,'claw',100,mode,profile,i==2)
     if not part.underground then rect(layer,part.x-29,part.y-4,58,3,teal)end
    end
    local impactAge=t-90
    local coil=ease((impactAge+26)/26)*(1-ease((impactAge+7)/7))
    local reach=ease((impactAge+5)/10)*(1-ease((impactAge-5)/19))
    local headX=center+(flip and 1 or -1)*(25-12*coil+22*reach)
    local headY=430-9*coil+12*reach
    if m.kind=='breath' then
     headX=headX+(flip and 1 or -1)*(-7*inhale+exhale*(15-25*sweep))
     headY=headY-7*inhale+exhale*(6+6*sweep)
    end
    C.drawDvalinWeeklyArt(layer,headX,headY,'head',115,mode,profile,flip)
    if m.kind=='breath' then
     drawBreathArt(foreground,c,t,headX+(flip and 38 or -38),headY-41)
     breathForecast(foreground,c,t,s,spec.center,rect)
     breathCue(foreground,c,t,headX+(flip and 38 or -38),headY-41,rect)
    end
   end
   if expose(w) then
    C.drawDvalinWeeklyArt(foreground,w.crystalX,spec.crystalY,'crystal',spec.crystalHeight,mode,profile,false)
    text(foreground,w.crystalX,322,'結晶・HP',purple)
    if t>=402 then text(foreground,w.crystalX,304,'起き上がる',pale)end
   end
   if c.left then
    if m.kind=='dive' and t<diveEnd then
     for x=c.left,c.right,18 do rect(layer,x,474,10,3,t>=diveStart and teal or pale)end
     -- Before the pass: the whole swept path. During it: the capsule tested on this tick.
     if t>=diveStart then
      if c.diveX then capsuleFill(layer,c.diveX-18,c.diveX+18,450,28,hurt) end
     else
      local reach=(c.right-c.left)*(diveEnd-diveStart-1)/(diveEnd-diveStart)
      local from=c.dir<0 and c.right-reach or c.left
      capsuleFill(layer,from-18,from+reach+18,450,28,warn)
     end
    elseif m.kind=='bite' and t<102 then
     for x=c.biteLeft,c.biteRight,16 do rect(layer,x,473,8,3,t>=90 and teal or pale)end
     -- The bite box (half of the perch, 70 px tall) fills on its hit ticks [90,102).
     rect(layer,c.biteLeft,410,c.biteRight-c.biteLeft,70,t>=90 and hurt or warn)
    elseif m.kind=='breath' and t<234 then
     local left,right,top,bottom=breathBounds(c)
     rect(layer,left,top,right-left,bottom-top,t>=90 and teal..'44' or pale..'22')
     rect(layer,left,bottom-6,right-left,3,teal)
    elseif m.kind=='giant' and t>=60 and t<192 then
     rect(layer,c.left,475,c.right-c.left,3,teal)
     -- The burst covers the whole platform up to 90 px; it fills on [180,192).
     rect(layer,c.left,390,c.right-c.left,90,t>=180 and hurt or warn)
     -- The orb lands on the floor and stays inside the burst (90 px tall).
     if t>=120 then local q=clamp((t-120)/60,0,1);orb(layer,c.center,210+270*q,90,mode,profile)end
    elseif m.kind=='floor' and t>=60 then
     rect(layer,c.left,474,c.right-c.left,4,purple..'66');text(layer,c.center,450,'亀裂・別の足場へ',pale)
     for i,floor in ipairs(spec.platforms)do if i~=c.zone then text(layer,floor.x+floor.w/2,450,'SAFE',teal)end end
    end
   end
   if m.kind=='bolts' and c.targets then
    for i=1,4 do
     local impact=i<=2 and 132 or 168
     if t<impact then
      local x0=480+(i%2==0 and 20 or -20);local x1=c.targets[(i-1)%2+1]
      for n=1,10 do local q=n/10;rect(layer,x0+(x1-x0)*q-1,210+240*q-1,2,2,pale..'66')end
     end
    end
   end
   if m.kind=='rain' and c.points then
    for i,x in ipairs(c.points)do
     local impact=90+i*30
     if t>=30+i*30 and t<impact+12 then
      rect(layer,x-25,474,50,4,pale)
      -- Each drop's column (50 x 90) fills on its 12 hit ticks.
      rect(layer,x-25,390,50,90,t>=impact and hurt or warn)
      if t>=impact-36 then local q=clamp((t-impact+36)/36,0,1);orb(layer,x,210+240*q,36,mode,profile)end
     end
    end
   end
   moveVfx(layer,s,w,spec,c,mode,profile)
   for _,ball in pairs(c.bolts)do if ball.lastTick==t then
    -- The area hit on this tick, with the orb (18 px, facing its travel) centred inside it.
    boltFill(layer,ball.fromX,ball.fromY,ball.x,ball.y,hurt)
    C.drawDvalinWeeklyArt(layer,ball.x,ball.y+9,'orb',18,mode,profile,ball.x<ball.fromX)
   end end
  end
  if w.breakTail then
   local q=w.breakTail.ticks/12
   for _,item in ipairs(w.breakTail.items) do
    local rad=math.max(4,math.floor(item.r*q))
    rect(layer,item.x-rad,item.y-rad,rad*2,rad*2,teal..'55')
   end
  end
  if w.hazard and not(c and c.move.kind=='exposure')then
   local floor=spec.platforms[w.hazard.zone]
   -- Solid strip over the whole platform while the floor is tested; dashes while it re-warns.
   if w.hazard.live then rect(layer,floor.x,476,floor.w,4,purple)
   else for x=floor.x+4,floor.x+floor.w-8,20 do rect(layer,x,476,12,4,purple..'66')end end
   text(layer,floor.x+floor.w/2,464,w.hazard.live and '危険な床' or '亀裂・再予告',purple)
  end
  if w.hazardFade and not(c and c.move.kind=='exposure')then
   -- The crack closes from both ends over 18 ticks after the floor's last tested tick.
   local floor=spec.platforms[w.hazardFade.zone];local q=w.hazardFade.ticks/hazardFade
   local inset=math.floor(floor.w/2*(1-q)+.5)
   for x=floor.x+4+inset,floor.x+floor.w-8-inset,20 do rect(layer,x,476,12,4,faded(fadePurple,q))end
  end
  local draws={};local prefix=#(f.storyPortals or {})*4
  for i=1,prefix do draws[#draws+1]=f.draws[i] end
  for _,draw in ipairs(layer.draws)do draws[#draws+1]=draw end
  for i=prefix+1,#f.draws do draws[#draws+1]=f.draws[i]end
  for _,draw in ipairs(foreground.draws)do draws[#draws+1]=draw end
  f.draws=draws
  rect(f,360,74,240,9,ink);rect(f,362,76,236*w.guard/spec.guard,5,teal)
  text(f,480,68,'体勢 '..w.guard..' / '..spec.guard,pale)
 end
 return dragon
end
