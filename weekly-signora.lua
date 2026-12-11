return function(C)
 local controller={}
 local avoid=C.aiAvoidTarget
 local colors={cryo='#9bd9f3',pyro='#ff864d'}
 local pale={cryo='#e9faff',pyro='#fff0ad'}
 local function clamp(x,lo,hi)return math.max(lo,math.min(hi,x)) end
 local function mix(a,b,q)return a+(b-a)*q end
 local function actor(s)
  local a=s.actors[s.active]
  if a and a.hp>0 then return a end
  for _,other in ipairs(s.actors) do if other.hp>0 then return other end end
 end
 local function body(e,x,y,height)
  e.x,e.y,e.drawHeight=x,y,height;e.hitTop=y-height;e.hitBottom=y
 end
 local function log(s,w,key,id,value)
  for _,party in ipairs(s.parties or {s}) do
   C.combatEvent(party,'signora:'..key,id or 0,w.primary.id,value)
  end
 end
 local function box(x,r,y,h) return {lo=x-r,hi=x+r,y=y,h=h} end
 local function pressureCenter(a,center)
  return a and a.x<center and 383 or 577
 end
 local function pressureBounds(x,y)
  return {lo=x-31,hi=x+31,y=y,h=99}
 end
 local function drawSealPressure(rect,a,spec,seal,tick)
  local pressure=seal.pressure
  if not pressure and tick<seal.nextPressure-12 then return end
  local x=pressure and pressure.x or pressureCenter(a,spec.center)
  local b=pressureBounds(x,spec.floorY)
  local active=pressure and tick>=pressure.active
  local color=active and '#f68053' or '#ffdf83'
  local top,width=b.y-b.h,b.hi-b.lo
  local stroke=active and 4 or 2
  rect(b.lo,top,width,stroke,color)
  rect(b.lo,b.y-stroke,width,stroke,color)
  rect(b.lo,top+stroke,stroke,b.h-2*stroke,color)
  rect(b.hi-stroke,top+stroke,stroke,b.h-2*stroke,color)
 end
 local function standing(a,shape)
  return a.hp>0 and a.x+9>=shape.lo and a.x-9<=shape.hi
    and a.y<=shape.y+6 and a.y>shape.y-shape.h
 end
 local function remove(s,w)
  for i=#s.enemies,1,-1 do if s.enemies[i]==w.primary then table.remove(s.enemies,i) end end
 end
 local function newClimate(temperature) return {temperature=temperature or 0,hold=0,lastFloor={}} end
 local function climate(w,party)
  local record=w.climates[party]
  if not record then record=newClimate();w.climates[party]=record end
  return record
 end
 local function clearEnvironment(w,keepTemperature)
  local climates=setmetatable({},{__mode='k'})
  if keepTemperature then
   for party,record in pairs(w.climates) do climates[party]=newClimate(record.temperature) end
  end
  w.climates=climates;w.floors={};w.devices={0,0}
 end
 local function cause(w,record,kind) record.cause={kind=kind,untilTick=w.clock+60} end
 local function transformation(s,w,spec)
  w.stage='transform';w.phase='transition';w.cast=nil;w.seal=nil;w.stageTick=0
  clearEnvironment(w,true);w.primary.invulnerable=true
  log(s,w,'WS09')
 end
 local function cocoon(s,w,spec)
  local e=w.primary
  w.stage='seal';w.phase='cocoon';w.stageTick=0;w.cast=nil
  w.seal={hp=spec.seal.strength,moths={},serial=0,spent=setmetatable({},{__mode='k'}),
   nextHit=setmetatable({},{__mode='k'}),tokens=setmetatable({},{__mode='k'}),
   nextMoths=spec.seal.opening,nextPressure=spec.seal.pressureFirst}
  w.sealResults=setmetatable({},{__mode='k'})
  clearEnvironment(w,true)
  body(e,spec.center,spec.floorY,115)
  e.invulnerable=true;e.noAutoTarget=true;e.aura=nil;e.burning=nil;e.applicationClocks=nil
  log(s,w,'WS08')
 end
 local function hitSeal(s,w,spec,cast,element)
  local seal=w.seal
  local inputAt=cast.playerInputAt
  local now=s.coop and s.coop.weeklySlot==w and s.coop.time or s.t
  if not seal.openedAt or not inputAt or s.t-inputAt>now-seal.openedAt+1e-8 or cast.reaction
     or seal.spent[cast] or w.clock<(seal.nextHit[s] or 0) then return false end
  local flame=element=='pyro'
  for _,part in ipairs(cast.damageElements or {}) do if part=='pyro' then flame=true end end
  local charge=flame and spec.seal.pyroCharge or spec.seal.plainCharge
  local source=flame and 'pyro' or 'plain'
  local token=seal.tokens[s]
  if token and inputAt>=token.at then
   charge=spec.seal.mothCharge;source='moth';seal.tokens[s]=nil
   log(s,w,'moth-used',cast.id,token.id)
  end
  seal.spent[cast]=true;seal.nextHit[s]=w.clock+spec.seal.hitInterval
  local removed=math.min(seal.hp,charge)
  seal.hp=math.max(0,seal.hp-charge)
  w.sealResults[s]={source=source,damage=removed,remaining=seal.hp,untilTick=w.clock+90}
  log(s,w,'seal-hit',cast.id,charge)
  C.combatNumber(s,w.primary,charge,'#ffdc8e')
  if s.coop then C.coopContact(s,w.primary,cast.id) end
  if seal.hp==0 then transformation(s,w,spec) end
  return true
 end
 local function contact(s,w,spec,cast,mult,color,element)
  if w.stage=='seal' then return hitSeal(s,w,spec,cast,element) end
  local e=w.primary
  if e.invulnerable or e.hp<=0 then return false end
  local resist=C.enemyResistance(cast,e,element)
  if resist>=1 then return false end
  local amount,critical=C.enemyHitDamage(s,cast,e,mult,element,resist)
  local floor=w.stage=='cryo' and spec.pyroHp or 0
  amount=math.min(amount,e.hp-floor)
  if amount<=0 then return false end
  s.hits=s.hits+1;s.damage=s.damage+amount
  C.combatNumber(s,e,critical and tostring(amount)..'!' or amount,color)
  C.combatEvent(s,'hit',cast.id,e.id,amount,cast.key)
  local last=s.events[#s.events];last.element=element;last.critical=not not critical;last.reaction=cast.reaction or false
  if s.coop then C.coopContact(s,e,cast.id) end
  if amount==e.hp then C.defeatEnemy(s,e,cast.id)
  else
   e.hp=e.hp-amount
   if e.hp==floor then cocoon(s,w,spec)
   elseif C.afterElementHit then C.afterElementHit(s,cast,e,cast.applicationElement or element,element,amount) end
  end
  return true
 end
 function controller.spawn(s,w,spec)
  w.stage='cryo';w.stageTick=0;w.clock=0;w.remainder=0
  w.index=1;w.cast=nil;w.rest=spec.noticeTicks;w.seal=nil;w.sealResults=nil;w.lastTornado=-math.huge;w.sinceTornado=3
  clearEnvironment(w)
  local e=w.primary;e.dir=-1;e.invulnerable=false;e.underground=false
  body(e,spec.center,spec.floorY,spec.artHeight)
  e.onCastContact=function(state,cast,_,mult,color,element) return contact(state,w,spec,cast,mult,color,element) end
 end
 function controller.attach(s,w)
  remove(s,w);s.enemies[#s.enemies+1]=w.primary
  s.grappleNodes={};s.selectedGrapple=nil
  for _,a in ipairs(s.actors) do a.grapple=nil end
 end
 function controller.cleanup(s,w)
  remove(s,w);w.cast=nil;w.seal=nil;w.sealResults=nil;w.primary.underground=true
  clearEnvironment(w)
 end
 function controller.leaveCoop(party,w)
  w.climates[party]=nil
  if w.seal then w.seal.tokens[party]=nil;w.seal.nextHit[party]=nil end
  if w.sealResults then w.sealResults[party]=nil end
 end
 local function damage(s,w,spec,c,index,a,amount,element,raises)
  if w.primary.hp<=0 then return end
  local hit=c.hit[index]
  if not hit then hit={};c.hit[index]=hit end
  if hit[a] then return end
  hit[a]=true
  local party=s.actorOwners and s.actorOwners[a] or s
  local actual=C.damageActor(party,a,amount,{id=w.primary.id,x=w.primary.x,y=w.primary.y,damageElement=element},true,true,c.id)
  if actual<=0 then return end
  log(party,w,c.id..':hit',a.id,index)
  if raises and a.id==party.active then
   local record=climate(w,party)
   if not c.raised[party] and w.clock>=(record.lastHeatHit or -60)+spec.temperature.hitInterval then
    c.raised[party]=true;record.lastHeatHit=w.clock
    record.temperature=math.min(100,record.temperature+spec.temperature.hitRise)
    cause(w,record,'hit')
   end
  end
 end
 local function area(s,w,spec,c,i,b,amount,element,raises)
  for _,a in ipairs(s.actors) do if standing(a,b) then damage(s,w,spec,c,i,a,amount,element,raises) end end
 end
 local function covered(a,f)
  return a.hp>0 and a.ground and math.abs(a.y-f.y)<5 and math.abs(a.x-f.x)<f.width/2
 end
 local function floorAt(s,a,floor)
  if not a then return floor,55,905 end
  for _,p in ipairs(s.platforms) do
   if p.y<floor and a.x>=p.x and a.x<=p.x+p.w and a.y<=p.y+5 then return p.y,p.x+24,p.x+p.w-24 end
  end
  return floor,55,905
 end
 local function inDevice(a,spec,index,radius)
  return a and a.hp>0 and math.abs(a.y-spec.floorY)<30 and math.abs(a.x-spec.temperature.deviceX[index])<=radius
 end
 local function hasSafeBand(floors,y,left,right,minBand)
  local segs={}
  for _,f in ipairs(floors) do
   if f.y==y then segs[#segs+1]={f.x-f.width/2,f.x+f.width/2} end
  end
  table.sort(segs,function(a,b) return a[1]<b[1] end)
  local cursor,best=left,0
  for _,seg in ipairs(segs) do
   if seg[1]>cursor then best=math.max(best,seg[1]-cursor) end
   if seg[2]>cursor then cursor=seg[2] end
  end
  if right>cursor then best=math.max(best,right-cursor) end
  return best>=minBand
 end
 local function addFloor(s,w,spec,x,y,width)
  local conf=spec.temperature
  if y==spec.floorY then for _,edge in ipairs(conf.deviceX) do
   if math.abs(edge-x)<conf.deviceRange+width/2 then return end
  end end
  local nextFloors={}
  for _,f in ipairs(w.floors) do
   if not (f.y==y and math.abs(f.x-x)<(f.width+width)/2) then nextFloors[#nextFloors+1]=f end
  end
  if #nextFloors>=conf.floorLimit then table.remove(nextFloors,1) end
  nextFloors[#nextFloors+1]={x=x,y=y,width=width,expires=w.clock+conf.floorTtl}
  local left,right=55,905
  if y~=spec.floorY then
   for _,p in ipairs(s.platforms) do
    if p.y==y and x>=p.x and x<=p.x+p.w then left,right=p.x,p.x+p.w;break end
   end
  end
  if not hasSafeBand(nextFloors,y,left,right,1.2*88) then return end
  w.floors=nextFloors
  log(s,w,'floor-set',0,x)
 end
 local function updateClimate(party,w,spec,input,element,releases)
  local a=actor(party);if not a then return end
  local conf=spec.temperature
  local record=climate(w,party)
  local device
  for i=1,2 do if w.clock>=w.devices[i] and inDevice(a,spec,i,conf.deviceRange) then device=i;break end end
  if device then
   record.temperature=math.max(0,record.temperature-conf.devicePerSecond/60)
   if input and input.interact and not party.auto then
    if record.heldDevice~=device or record.holdActor~=a then record.hold=0 end
    record.heldDevice=device;record.holdActor=a;record.hold=record.hold+1
    if record.hold>=conf.hold then releases[device]=releases[device] or party end
   else record.hold=0 end
  else
   record.hold=0;record.heldDevice=nil
   local rise=w.stage=='seal' and conf.sealPerSecond or conf.basePerSecond
   for _,f in ipairs(w.floors) do if covered(a,f) then rise=rise+conf.floorPerSecond;break end end
   record.temperature=math.min(100,record.temperature+rise/60)
  end
  for _,other in ipairs(party.actors) do
   if w.clock>=(record.lastFloor[other] or 0) and not (other==a and device) then
    for _,f in ipairs(w.floors) do if covered(other,f) then
     record.lastFloor[other]=w.clock+conf.hazardInterval
     if C.damageActor(party,other,conf.floorDamage,{id=w.primary.id,damageElement=element},false,false,'floor:'..element)>0 then
      if other.id==party.active then cause(w,record,'floor') end
      log(party,w,'floor-damage',other.id)
     end
     break
    end end
   end
  end
  if record.temperature<100 then record.nextExtreme=nil
  elseif not record.nextExtreme then record.nextExtreme=w.clock+conf.hazardInterval
  elseif w.clock>=record.nextExtreme then
   record.nextExtreme=w.clock+conf.hazardInterval
   if C.damageActor(party,a,conf.envDamage,{id=w.primary.id,damageElement=element},false,false,'temperature:'..element)>0 then
    cause(w,record,'overload');log(party,w,'temperature-damage',a.id)
   end
  end
 end
 local function releaseDevice(w,spec,parties,device,holder)
  local conf=spec.temperature
  w.devices[device]=w.clock+conf.recharge
  local other=3-device
  if w.clock<w.devices[other] then w.devices[other]=w.clock end
  local cleared=0
  for i=#w.floors,1,-1 do
   local f=w.floors[i]
   if f.y==spec.floorY and math.abs(f.x-conf.deviceX[device])<conf.clearRange+f.width/2 then
    table.remove(w.floors,i);cleared=cleared+1
   end
  end
  for _,party in ipairs(parties) do
   if inDevice(actor(party),spec,device,conf.deviceRange) then
    local record=climate(w,party)
    record.temperature=0;record.hold=0;record.nextExtreme=nil
    cause(w,record,'release')
    record.cause.release={side=device,floors=cleared}
   end
  end
  log(holder,w,'WS16:release',holder.active,device)
 end
 local function environment(s,w,spec,input)
  local parties=s.parties or {s}
  local releases={}
  local element=w.stage=='pyro' and 'pyro' or 'cryo'
  for i=#w.floors,1,-1 do if w.clock>=w.floors[i].expires then table.remove(w.floors,i) end end
  for _,party in ipairs(parties) do
   local held=s.parties and party.coopMember.input or input
   updateClimate(party,w,spec,held,element,releases)
  end
  for device=1,2 do
   if releases[device] then releaseDevice(w,spec,parties,device,releases[device]) end
  end
 end
 local function sealTick(s,w,spec)
  local seal,conf=w.seal,spec.seal
  local t=w.stageTick
  if t<conf.opening then return end
  if not seal.openedAt then seal.openedAt=s.t;w.primary.invulnerable=false end
  local a=actor(s)
  for i,moth in pairs(seal.moths) do
   if t>=moth.expires then
    seal.serial=seal.serial+1
    seal.moths[i]={id=seal.serial,x=conf.moths[i]+(i==1 and 36 or -36),expires=t+conf.mothTtl}
   else
    for _,party in ipairs(s.parties or {s}) do
     local picker=actor(party)
     if picker and not party.auto and not seal.tokens[party]
        and math.abs(picker.x-moth.x)<33 and math.abs(picker.y-spec.floorY)<36 then
      seal.tokens[party]={id=moth.id,at=party.t};seal.moths[i]=nil
      log(party,w,'moth-picked',picker.id,moth.id)
      break
     end
    end
   end
  end
  if t>=seal.nextMoths then
   seal.nextMoths=t+conf.mothCycle
   for i,x in ipairs(conf.moths) do if not seal.moths[i] then
    seal.serial=seal.serial+1;seal.moths[i]={id=seal.serial,x=x,expires=t+conf.mothTtl}
   end end
  end
  if t>=seal.nextPressure then
   seal.nextPressure=t+conf.pressureInterval
   local x=pressureCenter(a,spec.center)
   seal.pressure={x=x,active=t+60,hit={},id='WS08'}
  end
  local p=seal.pressure
  if p and t>=p.active then
   if t>=p.active+6 then seal.pressure=nil
   else area(s,w,spec,p,1,pressureBounds(p.x,spec.floorY),conf.pressureDamage,'cryo',false) end
  end
 end

 local function spread(x,deltas,lo,hi,y)
  local out={}
  for i,delta in ipairs(deltas) do out[i]={x=clamp(x+delta,lo,hi),y=y} end
  return out
 end
 local function lock(s,w,spec,c,i)
  local a=actor(s);local e=w.primary;local raw=a and a.x or spec.center
  local y,lo,hi=floorAt(s,a,spec.floorY)
  local x=clamp(raw,lo,hi)
  if i==1 then c.dir=raw>=e.x and 1 or -1;e.dir=c.dir end
  if c.id=='WS01' or c.id=='WS03' or c.id=='WS12' then
   c.points=spread(x,{-92,0,92},lo,hi,y)
  elseif c.id=='WS02' and c.key~='WS02' then
   c.targets[i]={x=raw,y=(a and a.y or spec.floorY)-42}
  elseif c.id=='WS05' then
   c.dest=clamp(raw+(c.dir>0 and -98 or 98),190,770)
   if math.abs(c.dest-raw)<70 then c.dest=clamp(raw+(raw<480 and 104 or -104),164,796) end
  elseif c.id=='WS06' or c.id=='WS07' then
   c.points={{x=x,y=y}}
  elseif c.id=='WS10' and c.key=='WS10.long' then
   c.points=spread(c.origin+c.dir*226,{-82,0,82},150,810,spec.floorY)
  elseif c.id=='WS13' and c.key=='WS13.giant' then
   c.targets[1]={x=raw,y=(a and a.y or spec.floorY)-40}
  elseif c.id=='WS14' then
   c.tornadoStart=clamp(c.origin,260,700)
   c.tornadoEnd=c.tornadoStart<=480 and 700 or 260
  end
 end
 local function start(s,w,spec,key)
  local move=spec.moves[key];local e=w.primary
  local c={key=key,id=key:sub(1,4),t=0,move=move,hit={},raised={},projectiles={},points={},targets={},
   origin=e.x,dir=e.dir,element=w.stage,floor=spec.floorY}
  for i in ipairs(move.locks) do lock(s,w,spec,c,i) end
  if c.id=='WS14' then w.lastTornado=w.clock;w.sinceTornado=0
  else w.sinceTornado=w.sinceTornado+1 end
  w.cast=c;w.phase='tell'
  log(s,w,c.id,0,w.stage=='pyro' and 2 or 1)
 end
 local function bands(c,i)
  local id=c.id
  if id=='WS01' or id=='WS03' or id=='WS12' then
   local p=c.points[i];return box(p.x,id=='WS01' and 35 or 40,p.y,id=='WS03' and 70 or 98)
  elseif id=='WS05' then return box(c.dest,75,c.floor,108)
  elseif id=='WS06' then local p=c.points[1];return box(p.x,53,p.y,120)
  elseif id=='WS07' then local p=c.points[1];return box(p.x,i==1 and 29 or 66,p.y,135)
  elseif id=='WS10' then
   if c.key=='WS10.long' and i>1 then local p=c.points[i-1];return box(p.x,36,p.y,116) end
   local far=c.origin+c.dir*(c.key=='WS10.long' and 306 or 194)
   return {lo=math.min(c.origin,far),hi=math.max(c.origin,far),y=c.floor,h=133}
  elseif id=='WS14' and i<3 then
   return {lo=math.min(c.tornadoStart,c.tornadoEnd)-43,hi=math.max(c.tornadoStart,c.tornadoEnd)+43,y=c.floor,h=114}
  elseif id=='WS14' then return box(480,126,c.floor,134) end
 end
 local function activeBand(c,i)
  if c.id=='WS14' and i<3 then return box(c.twister,45,c.floor,111) end
  return bands(c,i)
 end
 local function launch(s,w,c,i)
  local id=c.id
  local p={index=i,x=c.origin+c.dir*23,y=c.floor-56,start=c.t,dir=c.dir,life=60,radius=18,speed=8.8}
  if id=='WS02' and c.key=='WS02.seeking' then
   local target=c.targets[i];local dx,dy=target.x-p.x,target.y-p.y
   local length=math.max(1,math.sqrt(dx*dx+dy*dy));p.dx=dx/length*p.speed;p.dy=dy/length*p.speed
  elseif id=='WS04' then p.life,p.radius,p.ring=126,25,true
  elseif id=='WS11' then p.life,p.radius,p.speed,p.y=132,29,352/60,c.floor-30
  elseif id=='WS13' and c.key=='WS13.giant' then
   p.life,p.radius,p.giant,p.dest=132,34,true,c.targets[1]
  elseif id=='WS13' then p.life,p.radius,p.speed=96,17,440/60
  elseif id=='WS14' then
   p.life,p.radius,p.index,p.gust,p.speed=84,24,i,true,2.1
   local tip=i==1 and c.tornadoEnd or c.tornadoStart
   p.x,p.y=tip,c.floor-35
   local twin={index=i,x=tip,y=p.y,start=p.start,dir=-1,life=p.life,radius=p.radius,gust=true,speed=p.speed}
   c.projectiles[#c.projectiles+1]=twin;p.dir=1
  end
  c.projectiles[#c.projectiles+1]=p
  log(s,w,c.id..':spawn',0,i)
 end
 local function projectileTick(s,w,spec,c)
  for i=#c.projectiles,1,-1 do
   local p=c.projectiles[i];local age=c.t-p.start
   if age>=p.life then table.remove(c.projectiles,i)
   else
    local x,y=p.x,p.y
    local group=p.index
    if p.ring then
     local q=age/63
     x=x+p.dir*264*(q<1 and q or 2-q);group=q<1 and 1 or 2
    elseif p.giant then
     local q=age/132
     x=mix(x,p.dest.x,q);y=mix(y,p.dest.y,q)-math.sin(math.pi*q)*48
    else x=x+(p.dx or p.dir*p.speed)*age;y=y+(p.dy or 0)*age end
    p.drawX,p.drawY=x,y
    for _,a in ipairs(s.actors) do
     if a.hp>0 and math.abs(a.x-x)<p.radius+9 and a.y-8>=y-p.radius and a.y-76<=y+p.radius then
      damage(s,w,spec,c,group,a,c.move.damage,c.element,true)
     end
    end
   end
  end
 end
 local function attackTick(s,w,spec,c)
  local e=w.primary;c.t=c.t+1
  local t,id=c.t,c.id
  for i,when in ipairs(c.move.locks) do
   if t==when then lock(s,w,spec,c,i);log(s,w,id..':lock',0,i) end
  end
  if id=='WS05' then
   if t==54 then e.invulnerable=true;e.underground=true
   elseif t==90 then body(e,c.dest,c.floor,e.drawHeight);e.underground=false
   elseif t==102 then e.invulnerable=false end
  elseif id=='WS14' then
   if t==72 then e.invulnerable=true;e.underground=true
   elseif t==384 then body(e,480,c.floor,144);e.invulnerable=false;e.underground=false end
  end
  for i,when in ipairs(c.move.launches) do if t==when then launch(s,w,c,i) end end
  w.phase=t>=c.move.recovery and 'recovery' or 'tell'
  for i,win in ipairs(c.move.windows) do
   if t>=win[1] and t<win[2] then
    w.phase='active'
    if id=='WS14' and i<3 then
     local q=(t-win[1]+1)/(win[2]-win[1])
     c.twister=mix(c.tornadoStart,c.tornadoEnd,i==1 and q or 1-q)
    end
    area(s,w,spec,c,i,activeBand(c,i),c.move.damage,c.element,true)
    if w.primary.hp<=0 then return end
   end
  end
  if id=='WS14' and (t==144 or t==264) then c.twister=nil end
  for _,when in ipairs(c.move.floors) do if t==when then
   for i,win in ipairs(c.move.windows) do if win[1]==when then
    local b=bands(c,i);addFloor(s,w,spec,(b.lo+b.hi)/2,b.y,math.min(88,b.hi-b.lo))
   end end
  end end
  projectileTick(s,w,spec,c)
  if t>=c.move.total and w.primary.hp>0 then w.cast=nil;w.rest=spec.restTicks;w.phase='available' end
 end
 local function tick(s,w,spec,input)
  w.clock=w.clock+1;w.stageTick=w.stageTick+1
  if w.stage=='transform' then
   if w.stageTick>=spec.moves.WS09.total then
    w.stage='pyro';w.phase='available';w.stageTick=0;w.index=1;w.rest=30
    w.sealResults=nil
    clearEnvironment(w)
    body(w.primary,spec.center,spec.floorY,144);w.primary.noAutoTarget=false;w.primary.invulnerable=false
   end
   return
  end
  environment(s,w,spec,input)
  if w.stage=='seal' then sealTick(s,w,spec);return end
  if w.cast then attackTick(s,w,spec,w.cast);return end
  local e=w.primary;local a=actor(s)
  if not a then return end
  w.rest=w.rest-1
  local dx=a.x-e.x
  if math.abs(dx)>190 then
   e.dir=dx>0 and 1 or -1;body(e,clamp(e.x+e.dir*2.35,162,798),spec.floorY,e.drawHeight)
  end
  if w.rest>0 then return end
  local order=spec.orders[w.stage=='pyro' and 2 or 1]
  local key=order[w.index];w.index=w.index%#order+1
  if key=='WS14' and (w.clock-w.lastTornado<900 or w.sinceTornado<3) then key='WS11' end
  start(s,w,spec,key)
 end
 function controller.finish(s,w,spec,dt)
  -- The weekly host supplies the same held inputs to each 60 Hz server tick.
  local input=w.input or {}
  w.remainder=w.remainder+math.min(dt,1/30)*60
  while w.remainder>=1-1e-8 and w.primary.hp>0 do
   w.remainder=w.remainder-1;tick(s,w,spec,input)
  end
 end
 function controller.prepare(_,w,_,input) w.input=input end

 local function warnings(c,visual)
  local shapes={}
  if c.t>=c.move.recovery then return shapes end
  for i,win in ipairs(c.move.windows) do
   local appears=c.id=='WS07' and i==2 and 150 or 0
   if c.t>=appears and c.t<win[2] then
    local active=c.t>=win[1]
    shapes[#shapes+1]={shape=visual and active and activeBand(c,i) or bands(c,i),at=win[1],active=active}
   end
  end
  return shapes
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=C.currentWeeklyBoss(s)
  if w and spec.controller=='signora' then
   if w.cast then for _,warning in ipairs(warnings(w.cast)) do
    local b=warning.shape
    if warning.at-w.cast.t<=32 and standing(a,b) then
     local l,r=b.lo-38,b.hi+38
     if l>=20 and (r>940 or a.x-l<r-a.x) then return l end
     if r<=940 then return r end
    end
   end end
   for _,f in ipairs(w.floors) do if covered(a,f) then return a.x<f.x and f.x-f.width/2-24 or f.x+f.width/2+24 end end
  end
  if avoid then return avoid(s,a) end
 end

 local ease=C.stygianEase
 local function signoraPose(c)
  if not c or c.id~='WS01' and c.id~='WS03' and c.id~='WS06'
   and c.id~='WS10' and c.id~='WS12' then return end
  local gather,cast,returning=C.stygianBeat(c.t,c.move.windows,c.move.recovery)
  if gather+cast+returning==0 then return end
  local lean=12*gather-21*cast+7*returning
  local dip=12*gather-8*cast+5*returning
  return function(u,v)
   local raised=math.min(1,(1-v)*1.45)
   local hem=(u-.5)*math.sin(math.pi*v)
   return lean*raised+hem*(18*gather-22*cast),dip*raised
  end
 end
 -- Cryo key poses from the order-32 sheet (evidence/signora-weekly-pose-audit.json). Each sprite's
 -- legacy height is its height when the 112 px idle grid is drawn at 112 px and its pivot is the
 -- sheet's hem line, so drawHeight*legacy/112 keeps the idle's scale and floor.
 local function frostPose(c)
  if not c then return 'frost-ready' end
  local t,id,m=c.t,c.id,c.move
  if t>=m.recovery then
   if id=='WS01' then return 'frost-ready' end
   return t-m.recovery<24 and 'frost-lower' or 'frost-ready'
  end
  -- Age of the latest contact window that has started.
  local age
  for _,win in ipairs(m.windows) do if t>=win[1] then age=t-win[1] end end
  if id=='WS01' then
   return t<42 and 'frost-lift' or t<90 and 'frost-turn' or 'frost-close'
  elseif id=='WS02' then
   -- Pull the hand back, point 24 ticks before each launch, send it for 12, lower after the last.
   local last,nextAt
   for _,at in ipairs(m.launches) do
    if at<=t then last=at elseif not nextAt then nextAt=at end
   end
   if last and t-last<12 then return 'frost-send' end
   if not nextAt then return 'frost-lower' end
   return nextAt-t<=24 and 'frost-point' or 'frost-pull'
  elseif id=='WS03' then
   return age and age<12 and 'frost-close' or 'frost-turn'
  elseif id=='WS04' then
   return t<48 and 'frost-lift' or t<84 and 'frost-point' or t<147 and 'frost-send' or 'frost-turn'
  elseif id=='WS05' then
   return t<54 and 'frost-pull' or t<108 and 'frost-lift' or 'frost-close'
  elseif id=='WS06' then
   return t<66 and 'frost-turn' or 'frost-close'
  elseif id=='WS07' then
   return t<102 and 'frost-lift' or t<210 and 'frost-turn' or 'frost-close'
  end
  return 'frost-ready'
 end
 controller.bodyPose=frostPose
 local function iceShell(rect,x,y,height,damage,separating,tick)
  local step=height/12
  for i=0,11 do
   local v=(i+.5)/12
   local lift=math.sin(math.pi*v)^.77
   local width=12+40*lift
   local gap=separating*(5+26*(1-v))
   local shake=math.floor(math.sin(tick*.21+i*.6)*damage*2.5)
   local split=gap+shake
   local row=y-height+i*step
   rect(x-width-split,row,width,step+.25,'#597b9d')
   rect(x+gap-shake,row,width,step+.25,'#597b9d')
   rect(x-width*.81-split,row,width*.81,step+.15,'#91c7dd')
   rect(x+gap-shake,row,width*.70,step+.15,'#91c7dd')
   rect(x-width*.38-split,row,width*.38,step+.15,'#c0eff3')
   rect(x+gap-shake,row,width*.30,step+.15,'#c0eff3')
   if damage>.10 and i%3~=1 then
    rect(x-5-split,row+math.min(1,step*.2),5+math.floor(damage*7),math.max(1,step*.22),'#ffb676')
   end
  end
 end
 local function iceEdge(rect,band,active)
  local left,right=band.lo+3,band.hi-3
  local y=band.y-7
  local ink=active and '#3377a7' or '#83bddd'
  local light=active and '#c6f5ff' or '#b3dbed'
  for _,side in ipairs({-1,1}) do
   local x=side<0 and left or right-3
   rect(x,y-9,3,9,ink)
   rect(x+(side<0 and 3 or -3),y-6,3,6,light)
  end
  local count=math.max(1,math.floor((right-left)/24))
  for i=1,count do
   local x=math.floor(left+(right-left)*(i-.5)/count)-3
   rect(x,y-3,4,3,ink)
   rect(x+3,y-6,3,active and 6 or 3,light)
  end
 end
 local function windRoute(rect,c)
  local window=c.t<c.move.windows[1][1] and 1 or
   c.t>=c.move.windows[1][2] and c.t<c.move.windows[2][1] and 2
  if not window then return end
  local origin=window==1 and c.tornadoStart or c.tornadoEnd
  local goal=window==1 and c.tornadoEnd or c.tornadoStart
  local dir=goal>origin and 1 or -1
  local y=c.floor-12
  for step=1,5 do
   local x=math.floor(origin+(goal-origin)*step/6)
   rect(x-6,y,12,2,'#d78b62')
  end
  rect(goal-4,y-1,8,4,'#edba85')
  rect(goal+(dir>0 and -7 or 4),y-3,3,8,'#d78b62')
 end
 -- Order 22 tornado palette and poses.
 local windColors={'#542136','#8d3241','#c53e3b','#ed6142','#fc9f4b','#ffd56d'}
 local windFrames={[[000000000000000000000000000000000000000
000000000000000000000000000000000000000
000000000000000005211123600000000000000
000000000042600212233333212000000000000
000000002111001233333456665455000000000
000000612310000611356666666432300000000
000000123200006222666666660664130000000
000002443200612446666666666666051600000
000024443202134466666660066666665200000
000225442212334666666544444506666650000
000155441123336666433333333335666620000
006355453444356033333333333334566630000
002456654444304333333333333334456640000
002445654444643333333333333356446640000
002444555444433444444433333366556310000
002444444444344444444433332666421200000
002244444444444444444433326666120000000
000212234444444445565432566643100000000
000005212244444666654355433444212000000
000000006244456666442112444445543140000
000000000344666666544444444555544410000
000000005345666665444445555556654420000
000000002346666444444556666655665420000
000000002366664444445666666665665200000
000000002666634444466666654321564200000
000000026666334444666665332262542000000
000000026666334446666663322002340000000
000000022665334446666665320041600000000
000000003343333356666666520030000000000
000000000021112366666666645000000000000
000000000000003366554456655000000000000
000000000000000343444434520000000000000
000000000000002333444433200000000000000
000000000000002333444433000042240000000
000000000000023333566521000002432000000
000000000000002335665320000002452000000
000000000250000246654200006652553000000
000000001200210456644200012225541000000
000000024222260445655326224455320000000
000000144666221255566532344322500000000
000000145666665555666666666200000000000
000000212356666666666665522200000000000
000000006652212211222222260000000000000]],
[[000000000000000000000000000000000000000
000000000000000000000000000000000000000
000000000000000066000000000000000000000
000000000000221122211200000000000000000
000000000511223333333212000240000000000
000000061123333333212660000622260000000
000000212333334432200000000053425000000
000002133334444421122250000002442000000
000022333444444444444332224006344200000
000123334444444444444433331122444200000
000233334333444444444333333324442000000
002333323333344444444434556665426000000
002333333224444444445606666666522000000
002333322344444444566666666666662200000
000233344444444446666666666666666300000
005344444444444566654444443346666640000
002344444444444666666666544332666620000
000134444444444666666666654333566630000
000042234444566666666666663333466620000
000000512436666666666666666333666200000
000000023366666665433334666334663200000
000000535666666544443333466556220000000
000000266666644444444333663332000000000
000000236666334444444435433331000000000
000000022653334454444343332120000000000
000000000211234454444444320000000000000
000000000000213334444444350000000000000
000224000000052333444444420000000000000
000242000000002333666544436000000000000
000144200000001266666554436000000000000
000622215000013666665554310000000000000
000000000000136666666632400000000000000
000000000001466665443420000006000000000
000000000023666644443320000212220000000
000000000053666444433322000024520000000
000000000002464444533320000024530000000
000000000000213445653100022235510000000
000000061000002356666200023454250000000
000000022221100255565412233332000000000
000000246552200145566633445160000000000
000000246666211456666666666200000000000
000000522566666666666655322600000000000
000000000553211112212225000000000000000]]}
 -- End order 22 poses.
 local function windRuns(frame)
  local runs,above,y={},{},0
  for row in frame:gmatch('%d+') do
   local x,current=1,{}
   while x<=#row do
    local color=row:sub(x,x)
    local stop=x+1
    while stop<=#row and row:sub(stop,stop)==color do stop=stop+1 end
    if color~='0' then
     local prior=above[x]
     if prior and prior[3]==(stop-x)*2 and prior[5]==color then
      prior[4]=prior[4]+2
      current[x]=prior
     else
      local run={(x-1)*2,y,(stop-x)*2,2,color}
      runs[#runs+1]=run
      current[x]=run
     end
    end
    x=stop
   end
   above=current;y=y+2
  end
  return runs
 end
 local windPoses={windRuns(windFrames[1]),windRuns(windFrames[2])}
 local function windBody(rect,c)
  local windows=c.move.windows
  local x=c.twister or (c.t<windows[1][2] and c.tornadoStart or c.t<windows[2][2] and c.tornadoEnd or c.tornadoStart)
  local turn=math.floor(c.t/8)%2==0 and -1 or 1
  if not c.twister then
   for i=1,3 do
    local side=i%2==0 and turn or -turn
    rect(x+side*i*4-8,c.floor-8-i*13,16,3,'#d78b62')
   end
   return
  end
  local pose=windPoses[turn<0 and 1 or 2]
  for _,r in ipairs(pose) do
   rect(x-39+r[1],c.floor-88+r[2],r[3],r[4],windColors[tonumber(r[5])])
  end
 end
 function controller.observe(f,s,w,spec,mode,profile)
  local e,c,seal=w.primary,w.cast,w.seal
  local v=f.weeklyBoss
  local element=w.stage=='pyro' and 'pyro' or 'cryo'
  v.formName=w.stage=='pyro' and '炎' or w.stage=='cryo' and '氷' or nil
  v.x,v.y,v.signoraStage=e.x,e.y,w.stage
  v.damageable=e.hp>0 and not e.invulnerable and not e.underground
  v.phaseHp={{name='氷',max=spec.cryoHp,hp=math.max(0,e.hp-spec.pyroHp)},
   {name='炎',max=spec.pyroHp,hp=math.min(e.hp,spec.pyroHp)}}
  v.move=w.stage=='transform' and 'WS09' or w.stage=='seal' and 'WS08' or c and c.id or nil
  v.moveTick=c and c.t or w.stageTick
  v.label=w.stage=='seal' and '氷の繭' or w.stage=='transform' and '焔蝶の羽化' or
    c and (c.t>=c.move.recovery and '反撃の隙' or c.move.title) or '構え'
  local record=climate(w,s)
  v.temperature=record.temperature;v.temperatureLabel=element=='cryo' and '極寒' or '灼熱'
  v.deviceLabel=element=='cryo' and '炎心' or '霜眼'
  v.devices={math.max(0,w.devices[1]-w.clock),math.max(0,w.devices[2]-w.clock)}
  v.deviceHold=0;v.deviceTotal=spec.temperature.hold
  local current=actor(s)
  v.deviceEnabled=current~=nil and w.stage~='transform' and w.phase~='clear'
  if v.deviceEnabled then
   local conf,nearest=spec.temperature,math.huge
   for i,x in ipairs(conf.deviceX) do
    local distance=math.abs(current.x-x)
    if v.devices[i]==0 and distance<nearest then
     nearest=distance
     v.deviceCue={side=i,inRange=inDevice(current,spec,i,conf.deviceRange),
      needsGround=distance<=conf.deviceRange and math.abs(current.y-spec.floorY)>=30}
    end
   end
  end
  if v.deviceCue and v.deviceCue.inRange and v.deviceCue.side==record.heldDevice and record.holdActor==current then
   v.deviceHold=record.hold
  end
  local recent=record.cause and record.cause.untilTick>w.clock and record.cause
  v.cause=recent and recent.kind or nil
  v.deviceRelease=recent and recent.release or nil
  local strike=w.sealResults and w.sealResults[s]
  if strike and strike.untilTick>w.clock then
   v.sealStrike={source=strike.source,damage=strike.damage,remaining=strike.remaining}
  end
  if seal then
   v.seal={hp=seal.hp,max=spec.seal.strength,ready=seal.openedAt~=nil,
    carrying=seal.tokens[s]~=nil,moths={}}
   for i=1,2 do local m=seal.moths[i];if m then v.seal.moths[#v.seal.moths+1]={x=m.x,id=m.id} end end
  end
  if e.hp<=0 then return end
  local function rect(x,y,width,height,color,opacity)
   f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=width,h=height,color=color,opacity=opacity}
  end
  local function text(x,y,label,color)
   f.draws[#f.draws+1]={kind='text',x=x-s.camera,y=y,text=label,color=color,size=15}
  end
  for _,floor in ipairs(w.floors) do
   rect(floor.x-floor.width/2,floor.y-7,floor.width,7,colors[element])
   rect(floor.x-floor.width/2+2,floor.y-8,math.max(1,floor.width-4),2,pale[element])
  end
  for i,x in ipairs(spec.temperature.deviceX) do
   local hue=v.devices[i]>0 and '#777d85' or element=='cryo' and '#ff964c' or '#8be5f3'
   rect(x-23,spec.floorY-16,46,16,'#4b4b61');rect(x-8,spec.floorY-62,16,48,hue)
   rect(x-15,spec.floorY-49,30,15,hue);rect(x-4,spec.floorY-53,8,10,'#fff3bd')
   text(x,spec.floorY-76,v.deviceLabel,hue)
   if v.deviceCue and v.deviceCue.side==i and v.deviceHold>0 then
    rect(x-20,spec.floorY-99,40,4,'#4b4b61')
    rect(x-20,spec.floorY-99,40*v.deviceHold/v.deviceTotal,4,'#fff3bd')
   end
  end
  if c then
   local bounds=warnings(c,true)
   for _,warn in ipairs(bounds) do local b=warn.shape
    rect(b.lo,b.y-b.h,b.hi-b.lo,b.h,warn.active and '#ff875c' or '#ffe3a8',warn.active and .38 or .19)
    rect(b.lo+2,b.y-4,b.hi-b.lo-4,3,warn.active and '#ff875c' or '#ffecb1')
   end
   if c.id=='WS07' then
    for _,warn in ipairs(bounds) do iceEdge(rect,warn.shape,warn.active) end
   elseif c.id=='WS14' then windRoute(rect,c)
   elseif (c.id=='WS02' or c.id=='WS04' or c.id=='WS11' or c.id=='WS13') and c.move.launches then
    local py=c.id=='WS11' and c.floor-30 or c.floor-52
    for _,at in ipairs(c.move.launches) do
     if c.t<at and at-c.t<=48 then
      local col=element=='cryo' and '#9fe9ff' or '#ff9d6e'
      for step=1,9 do
       local rx=c.origin+c.dir*(step*32)
       if rx>=20 and rx<=940 then rect(rx-6,py-1,12,3,col,.65) end
      end
      break
     end
    end
   end
   if c.id=='WS04' and c.t>=117 and c.t<147 then text(c.origin+c.dir*205,c.floor-65,'↶ 折り返し','#e9faff') end
   if c.id=='WS05' and c.t<102 then rect(c.dest-38,c.floor-6,76,6,pale[element]) end
   for _,p in ipairs(c.projectiles) do
    local x,y=p.drawX or p.x,p.drawY or p.y
    rect(x-p.radius,y-p.radius,p.radius*2,p.radius*2,colors[element],.66)
    rect(x-math.floor(p.radius/2),y-10,p.radius,6,pale[element])
   end
   if c.id=='WS14' and e.underground then
    windBody(rect,c)
   end
  end
  if w.stage=='seal' or w.stage=='transform' then
   local t=w.stageTick
   local forming=seal and ease(t/62) or 1
   local opening=not seal and ease(t/105) or 0
   if seal and forming<1 then
    local ready=C.signoraWeeklyArt['frost-ready']
    C.drawTallerHumanArt(f,ready,e.x-s.camera,e.y,
     (spec.artHeight-32*forming)*ready.profiles.legacy.height/112,mode,profile,e.dir>0,1-forming,w.clock/60)
   elseif not seal and t>=72 then
    local rising=ease((t-72)/73)
    C.drawTallerHumanArt(f,C.signoraWeeklyArt.pyro,e.x-s.camera,e.y,
     94+50*rising,mode,profile,e.dir>0,rising,w.clock/60)
   end
   if seal or opening<1 then
    local damage=seal and 1-seal.hp/spec.seal.strength or 1
    local height=seal and 24+91*forming or 115-105*opening
    iceShell(rect,e.x,e.y,height,damage,opening,t)
   end
   if seal then
    for _,m in pairs(seal.moths) do
     local y=spec.floorY-38+math.sin(w.clock/10)*3
     rect(m.x-13,y-6,9,12,'#ffd98b');rect(m.x+5,y-6,9,12,'#ffd98b')
     rect(m.x-3,y-4,6,8,'#fff5cb')
    end
    drawSealPressure(rect,actor(s),spec,seal,t)
   end
  elseif not e.underground then
   if element=='cryo' then
    -- The sheet poses carry the hand motion, so they are not bent again by signoraPose.
    v.pose=frostPose(c)
    local art=C.signoraWeeklyArt[v.pose]
    C.drawTallerHumanArt(f,art,e.x-s.camera,e.y,e.drawHeight*art.profiles.legacy.height/112,
     mode,profile,e.dir>0,nil,w.clock/60,nil,4)
   else
    v.pose='pyro'
    C.drawTallerHumanArt(f,C.signoraWeeklyArt.pyro,e.x-s.camera,e.y,e.drawHeight,
     mode,profile,e.dir>0,nil,w.clock/60,signoraPose(c),4)
   end
  end
  if seal then
   local function drawMoth(party,offset)
    local a=actor(party)
    if a and seal.tokens[party] then text(a.x,a.y-offset,'紅蓮蛾','#ffde91') end
   end
   drawMoth(s,104)
   if s.coop and s.coop.weeklySlot==w then
    for _,member in ipairs(s.coop.members) do
     if member.online and member.state~=s and C.sharesCoopField(member.state) then drawMoth(member.state,132) end
    end
   end
  end
 end
 return controller
end
