return function(C)
 local controller={}
 local previousAvoid=C.aiAvoidTarget
 local clamp=function(x,lo,hi) return math.max(lo,math.min(hi,x)) end
 local mix=function(a,b,t) return a+(b-a)*clamp(t,0,1) end
 local purple,pale,dark='#bd9afa','#f4e9ff','#583c8b'
 local function actor(s) return s.actors[s.active] end
 local function target(s,e)
  if not s.parties then return actor(s) end
  local best,distance=nil,math.huge
  for _,party in ipairs(s.parties) do
   local a=actor(party)
   if a.hp<=0 then a=party.actors[3-party.active] end
   local dx=math.abs(a.x-e.x)
   if a.hp>0 and dx<distance then best,distance=a,dx end
  end
  return best or e
 end
 local function ownLog(s,w,key,owner,value) C.combatEvent(s,'raiden:'..key,owner or 0,w.primary.id,value or 0) end
 local function log(s,w,key,owner,value)
  for _,party in ipairs(s.parties or {s}) do ownLog(party,w,key,owner,value) end
 end
 local function body(e,x,y,h)
  e.x,e.y,e.hitTop,e.hitBottom=x,y,y-h,y
 end
 local function band(x,r,y,h) return {lo=x-r,hi=x+r,y=y,h=h} end
 local function ahead(x,dir,near,far,y,h)
  local a,b=x+dir*near,x+dir*far
  return {lo=math.min(a,b),hi=math.max(a,b),y=y,h=h}
 end
 local function inside(a,b)
  return a.hp>0 and a.x>=b.lo and a.x<=b.hi and a.y>=b.y-b.h and a.y<=b.y+6
 end
 local function remove(s,e)
  for i=#s.enemies,1,-1 do if s.enemies[i]==e then table.remove(s.enemies,i) end end
 end
 local function clearObjects(s,w)
  for _,e in ipairs(w.objects or {}) do remove(s,e) end
  w.objects={}
 end
 local function spawnObject(s,w,spec,c,kind,x,index,accept,contact)
  local e={id=spec.entity+200+index,custom=true,boss=true,weeklyPart=true,noRewards=true,noAutoTarget=true,
    kind=kind,index=index,hp=1,maxhp=1,warning=0,respawn=math.huge,acceptsCast=accept,onCastContact=contact}
  body(e,x,spec.floorY,kind=='shade' and 106 or 57)
  w.objects[#w.objects+1]=e
  s.enemies[#s.enemies+1]=e
  return e
 end
 local function manual(s,w,cast,opened)
  -- Compare elapsed time because a guest's input timestamp uses that player's clock.
  local now=s.coop and s.coop.weeklySlot==w and s.coop.time or s.t
  return opened and cast.playerInputAt and not cast.reaction and not cast.growthAI
   and s.t-cast.playerInputAt<=now-opened+1e-8
 end
 local function weakKeys() return setmetatable({},{__mode='k'}) end
 local function spend(c,cast,owner,ownerClock,spent,delay)
  if not owner or spent[cast] or (ownerClock[owner] or -math.huge)+delay>c.t then return false end
  spent[cast]=true;ownerClock[owner]=c.t
  return true
 end
 local function contribution(s,w,cast)
  if s.coop then C.coopContact(s,w.primary,cast.id) end
 end
 local function elements(cast,element,get)
  local n=get(element)
  for _,part in ipairs(cast.damageElements or {}) do n=math.max(n,get(part)) end
  for _,part in ipairs(cast.elements or {}) do n=math.max(n,get(part)) end
  return n
 end
 local function posture(s,w,spec,stage,key)
  clearObjects(s,w);w.stage=stage;w.phase=stage;w.cast=nil;w.rest=spec.restTicks;w.stageTick=0
  local e=w.primary
  e.invulnerable=stage=='awaken' or stage=='collapse'
  e.underground=false;e.noAutoTarget=e.invulnerable
  local h=stage=='armored' and 144 or 112
  body(e,e.x,spec.floorY,h)
  if key then log(s,w,key) end
 end
 local function armorHit(s,w,spec,cast,element)
  local a=spec.armor
  local owner=s.actors[cast.id]
  if not owner or not manual(s,w,cast,w.armorOpened) or w.armorTouched[cast] or
    w.clock<(w.armorOwners[owner] or -math.huge)+a.hitInterval then return end
  local used=0
  for i=#w.armorWindow,1,-1 do
   local hit=w.armorWindow[i]
   if w.clock>=hit.tick+60 then table.remove(w.armorWindow,i) else used=used+hit.value end
  end
  local n=elements(cast,element,function(el)
   return (el=='pyro' or el=='cryo') and 2 or (el=='electro' or el=='physical' or not el) and .25 or 1
  end)
  n=math.min(n,a.hitBudget-used,w.armor)
  if n<=0 then return end
  w.armorTouched[cast]=true;w.armorOwners[owner]=w.clock
  w.armorWindow[#w.armorWindow+1]={tick=w.clock,value=n}
  w.armor=w.armor-n;log(s,w,'WR18:hit',cast.id,n)
 end
 local function contact(s,w,spec,cast,mult,color,element)
  local e=w.primary
  if e.invulnerable or e.hp<=0 then return false end
  local resistance=C.enemyResistance(cast,e,element)
  if resistance>=1 then return false end
  local n,critical=C.enemyHitDamage(s,cast,e,mult,element,resistance)
  n=math.min(n,e.hp);s.hits=s.hits+1;s.damage=s.damage+n
  C.combatNumber(s,e,critical and (n..'!') or n,color)
  C.combatEvent(s,'hit',cast.id,e.id,n,cast.key)
  local event=s.events[#s.events];event.element=element;event.critical=not not critical;event.reaction=cast.reaction or false
  contribution(s,w,cast)
  if n==e.hp then C.defeatEnemy(s,e,cast.id);return true end
  e.hp=e.hp-n
  if w.stage=='armored' and w.armor>0 then armorHit(s,w,spec,cast,element) end
  if C.afterElementHit then C.afterElementHit(s,cast,e,cast.applicationElement or element,element,n) end
  return true
 end
 function controller.spawn(s,w,spec)
  w.clock,w.stageTick,w.remainder=0,0,0
  w.omen,w.omenTicks,w.armor,w.armorTime=0,0,0,0
  w.weapon,w.weaponCasts,w.normalIndex=1,0,{1,1}
  w.primary.dir=-1
  posture(s,w,spec,'normal');w.rest=spec.noticeTicks
  w.primary.onCastContact=function(state,cast,_,mult,color,element) return contact(state,w,spec,cast,mult,color,element) end
 end
 function controller.attach(s,w)
  remove(s,w.primary);s.enemies[#s.enemies+1]=w.primary
  s.grappleNodes={};s.selectedGrapple=nil
  for _,a in ipairs(s.actors) do a.grapple=nil end
 end
 function controller.cleanup(s,w)
  clearObjects(s,w);remove(s,w.primary)
  w.cast=nil;w.primary.underground=true;w.armorWindow={};w.armorOwners={};w.armorTouched={}
 end
 local function waves(c,i)
  local xs=i<4 and {c.posts[i]} or c.posts
  for _,x in ipairs(xs) do
   for dir=-1,1,2 do c.waves[#c.waves+1]={x=x,dir=dir,start=c.t,group=i} end
  end
 end
 local function stop(s,w,spec,c,duration,x)
  clearObjects(s,w)
  c.downUntil=c.t+duration;c.waves={};w.phase='recovery'
  w.primary.invulnerable=false;w.primary.noAutoTarget=false
  body(w.primary,x or w.primary.x,spec.floorY,112)
  log(s,w,c.id..':down')
 end
 local function eyes(s,w,spec,c)
  c.opened=s.t
  local xs=c.key=='WR05' and {spec.center} or {192,480,768}
  for i,x in ipairs(xs) do
   local e=spawnObject(s,w,spec,c,'eye',x,i,
    function(cast,state) return w.cast==c and c.t<360 and manual(state,w,cast,c.opened) end,
    function(state,cast,obj)
     if not spend(c,cast,state.actors[cast.id],obj.owners,obj.spent,spec.objects.cooldown) then return false end
     contribution(state,w,cast)
     obj.charges=obj.charges-1;log(state,w,'WR05:hit',cast.id,obj.index)
     if obj.charges==0 then
      obj.hp=0;remove(state,obj);c.eyes=c.eyes-1
      if c.eyes==0 then stop(state,w,spec,c,spec.objects.eyePause) end
     end
     return true
    end)
   e.charges=spec.objects.eyeHits;e.owners=weakKeys();e.spent=weakKeys()
  end
  c.eyes=#xs
  w.primary.underground=true;w.primary.invulnerable=true
 end
 local function nearestShade(s,w)
  local x=actor(s).x;local best=nil
  for _,e in ipairs(w.objects) do
   if e.hp>0 and (not best or math.abs(x-e.x)<math.abs(x-best.x)) then best=e end
  end
  return best
 end
 local function shades(s,w,spec,c)
  local prev=w.shadeIndex or 0
  local pick=(math.floor(w.clock*7+w.primary.hp*3+(s.hits or 0)*11))%4+1
  if pick==prev then pick=pick%4+1 end
  c.correct=pick;w.shadeIndex=c.correct
  c.choices=weakKeys()
  for i,x in ipairs({144,365,595,816}) do
   spawnObject(s,w,spec,c,'shade',x,i,
    function(cast,state)
     if w.cast~=c or not manual(state,w,cast,c.opened) then return false end
     if c.choices[cast]==nil then c.choices[cast]=nearestShade(state,w) or false end
     return c.choices[cast] and c.choices[cast].index==i
    end,
    function(state,cast,obj)
     obj.hp=0;remove(state,obj)
     log(state,w,'WR06:choice',cast.id,i)
     if i==c.correct then
      contribution(state,w,cast);stop(state,w,spec,c,spec.objects.shadePause,x)
     end
     return true
    end)
  end
  w.primary.underground=true;w.primary.invulnerable=true
 end
 local function openFlower(s,w,spec,c)
  local rule=spec.objects
  c.opened=s.t;c.owners=weakKeys();c.spent=weakKeys();c.charges=0
  c.flower=spawnObject(s,w,spec,c,'flower',c.location,1,
   function(cast,state) return w.cast==c and c.t<rule.flowerLockout and c.charges<rule.flowerHits and manual(state,w,cast,c.opened) end,
   function(state,cast,_,_,_,element)
    if not spend(c,cast,state.actors[cast.id],c.owners,c.spent,rule.cooldown) then return false end
    local n=elements(cast,element,function(el) return el=='electro' and rule.flowerHits or 1 end)
    c.charges=math.min(rule.flowerHits,c.charges+n)
    contribution(state,w,cast)
    log(state,w,'WR14:charge',cast.id,c.charges)
    return true
   end)
 end
 local function lock(s,w,spec,c,i)
  local e=w.primary;local a=target(s,e)
  local dir=a.x>=e.x and 1 or -1
  if i==1 then c.dir=dir;e.dir=dir;c.origin=e.x end
  local id=c.id
  if id=='WR02' then c.land=clamp(a.x,124,836)
  elseif id=='WR04' then
   if i==1 then c.to=clamp(c.origin+dir*176,80,880)
   else c.back=clamp(c.to-c.dir*220,80,880) end
  elseif id=='WR05' then eyes(s,w,spec,c)
  elseif id=='WR06' then shades(s,w,spec,c)
  elseif id=='WR07' then c.land=clamp(a.x,315,645)
  elseif id=='WR12' then c.posts={240,480,720}
  elseif id=='WR13' then c.land=clamp(a.x,170,790)
  elseif id=='WR14' then openFlower(s,w,spec,c) end
  log(s,w,id..':lock',0,i)
 end
 local function shape(spec,c,i)
  local y,id,x,d=spec.floorY,c.id,c.origin,c.dir
  if id=='WR01' then return ahead(x,d,12,i==3 and 220 or 176,y,i==3 and 132 or 114)
  elseif id=='WR02' then return i==1 and band(c.land,88,y,96) or band(c.land+d*70,31,y,162)
  elseif id=='WR03' then return ahead(x,d,12,i==3 and 185 or 150,y,108)
  elseif id=='WR04' then
   local from,to=x,c.to
   if i==2 then from,to=c.to,c.back end
   return from and to and {lo=math.min(from,to)-15,hi=math.max(from,to)+15,y=y,h=81}
  elseif id=='WR07' then return band(c.land,i==1 and 69 or 176,y,i==1 and 75 or 140)
  elseif id=='WR10' then return ahead(x,d,44,i==1 and 317 or 282,y,i==1 and 82 or 150)
  elseif id=='WR11' then
   if c.key=='WR11.sweep' then return ahead(x,d,30,i==1 and 268 or 294,y,i==1 and 99 or 150) end
   return ahead(x,d,24,352,y,49)
  elseif id=='WR13' then return i==3 and band(c.land,106,y,112) or ahead(x,d,22,227,y,99) end
 end
 local function shadeWave(y) return {lo=156,hi=804,y=y,h=57} end
 local function deal(s,w,spec,c,i,a,x)
  if w.primary.hp<=0 then return end
  local hit=c.hit[i]
  if not hit then hit={};c.hit[i]=hit end
  if hit[a] then return end
  hit[a]=true
  local party=s.actorOwners and s.actorOwners[a] or s
  local n=C.damageActor(party,a,c.move.damage,{id=w.primary.id,x=x,y=spec.floorY,damageElement='electro'},true,true,c.id)
  if n>0 then
   ownLog(party,w,c.id..':hit',a.id,i)
   if w.stage=='normal' and not c.raised and a.id==party.active and not party.auto then
    c.raised=true;w.omen=math.min(spec.omen.max,w.omen+spec.omen.onHit)
   end
  end
 end
 local function area(s,w,spec,c,i,b)
  for _,a in ipairs(s.actors) do if inside(a,b) then deal(s,w,spec,c,i,a,(b.lo+b.hi)/2) end end
 end
 local function start(s,w,spec,key,flower)
  local e=w.primary;local a=target(s,e)
  local c={key=key,id=key:sub(1,4),t=0,move=spec.moves[key],hit={},waves={},origin=e.x,dir=a.x>=e.x and 1 or -1,
    land=clamp(a.x,170,790)}
  c.to=clamp(c.origin+c.dir*176,80,880);c.back=clamp(c.to-c.dir*220,80,880)
  if key=='WR14' then
   c.location=s.parties and spec.center or (a.x<480 and 192 or 768);w.flowerCount=w.flowerCount+1
   e.invulnerable=true;e.noAutoTarget=true
  elseif key=='WR15' then c.location,c.charges=flower.location,flower.charges end
  w.cast=c;w.phase='tell'
  if c.move.locks[1]==0 then lock(s,w,spec,c,1) end
  log(s,w,c.id)
 end
 local function inDome(a,x,spec)
  local dx=(a.x-x)/spec.objects.flowerRadius
  local dy=math.max(0,spec.floorY-a.y)/126
  return a.hp>0 and dx*dx+dy*dy<=1
 end
 local function finishCast(s,w,spec)
  clearObjects(s,w);w.cast=nil;w.phase='available';w.rest=spec.restTicks
  local e=w.primary
  e.underground=false;e.invulnerable=false;e.noAutoTarget=false
 end
 local function attack(s,w,spec,c)
  c.t=c.t+1
  local t,id,e,y=c.t,c.id,w.primary,spec.floorY
  if c.downUntil then if t>=c.downUntil then finishCast(s,w,spec) end;return end
  for i,when in ipairs(c.move.locks) do if t==when then lock(s,w,spec,c,i) end end
  if id=='WR02' and t>=72 and t<=120 then
   body(e,mix(c.origin,c.land,(t-72)/48),y-106*math.sin(math.pi*(t-72)/48),112)
  elseif id=='WR04' then
   if t>=72 and t<=96 then body(e,mix(c.origin,c.to,(t-72)/24),y,112)
   elseif t>=156 and t<=180 then body(e,mix(c.to,c.back,(t-156)/24),y,112) end
  elseif id=='WR06' and t==spec.objects.shadeReady then c.opened=s.t
  elseif (id=='WR05' and t==372) or (id=='WR06' and t==480) then
   clearObjects(s,w);e.underground=false;e.invulnerable=false
  end
  w.phase=t>=c.move.recovery and 'recovery' or 'tell'
  for i,win in ipairs(c.move.windows) do
   if t>=win[1] and t<win[2] then
    w.phase='active'
    local b=shape(spec,c,i)
    if b then area(s,w,spec,c,i,b)
    elseif id=='WR05' then
     for _,eye in ipairs(w.objects) do if eye.hp>0 then area(s,w,spec,c,eye.index,band(eye.x,88,y,176)) end end
    elseif id=='WR06' then
     area(s,w,spec,c,i,shadeWave(y))
    elseif id=='WR15' and t==win[1] then
     c.slashResults={}
     for _,a in ipairs(s.actors) do
      local before=a.hp
      local protected=c.charges==spec.objects.flowerHits and inDome(a,c.location,spec)
      if protected then
       ownLog(s.actorOwners and s.actorOwners[a] or s,w,'WR15:protected',a.id)
      else deal(s,w,spec,c,i,a,spec.center) end
      if before>0 then c.slashResults[a]=protected and 'protected' or a.hp<before and 'hit' or 'unharmed' end
     end
     w.armor=math.max(0,w.armor-spec.armor.slashDrain)
     log(s,w,'WR15:drain',0,spec.armor.slashDrain)
    end
   end
  end
  for i,when in ipairs(c.move.launches) do
   if t==when then waves(c,i);log(s,w,id..':spawn',0,i) end
  end
  for i=#c.waves,1,-1 do
   local p=c.waves[i];local age=t-p.start
   p.drawX=p.x+p.dir*age*440/60
   if age>=c.move.projectileTtl or p.drawX<-38 or p.drawX>998 then table.remove(c.waves,i)
   else area(s,w,spec,c,p.group,band(p.drawX,24,y,54)) end
  end
  if t<c.move.total then return end
  if id=='WR14' then
   local valid=false
   for _,obj in ipairs(s.enemies) do
    if obj==c.flower and obj.hp>0 then valid=true;break end
   end
   clearObjects(s,w)
   if valid then start(s,w,spec,'WR15',c);return end
   log(s,w,'WR14:cancel')
  elseif id=='WR15' then
   w.lastFlower=w.armorTime;w.sinceFlower=0
  end
  finishCast(s,w,spec)
 end
 local function tick(s,w,spec)
  w.clock=w.clock+1;w.stageTick=w.stageTick+1
  local stage,e,c,t=w.stage,w.primary,w.cast,w.stageTick
  if stage=='awaken' then
   if t==120 then w.armor=spec.armor.max end
   if t==spec.moves.WR09.total then
    posture(s,w,spec,'armored');w.armorTime=0;w.armorOpened=s.t
    w.armorTouched=weakKeys();w.armorOwners=weakKeys();w.armorWindow={}
    w.armorIndex=1;w.flowerCount=0;w.sinceFlower=0;w.lastFlower=0
   end
   return
  elseif stage=='collapse' then
   if t==spec.moves.WR16.recovery then e.invulnerable=false;e.noAutoTarget=false;w.phase='recovery' end
   if t==spec.moves.WR16.total then posture(s,w,spec,'repair','WR17') end
   return
  elseif stage=='repair' then
   if t==spec.moves.WR17.recovery then w.omen=0;w.omenTicks=0;w.weapon=3-w.weapon;w.weaponCasts=0 end
   if t==spec.moves.WR17.total then posture(s,w,spec,'normal') end
   return
  elseif stage=='switch' then
   if t>=spec.omen.switchTicks then w.weapon=3-w.weapon;w.weaponCasts=0;posture(s,w,spec,'normal') end
   return
  elseif stage=='normal' and not (c and c.downUntil) then
   w.omenTicks=w.omenTicks+1
   if w.omenTicks%spec.omen.period==0 then w.omen=math.min(spec.omen.max,w.omen+1) end
  elseif stage=='armored' then
   if not (c and (c.id=='WR14' or c.id=='WR15')) then
    w.armorTime=w.armorTime+1;w.armor=math.max(0,w.armor-spec.armor.perSecond/60)
   end
   if (w.armor<=0 or w.armorTime>=spec.armor.limit) and not (c and c.id=='WR15') then
    w.armor=0;posture(s,w,spec,'collapse','WR16');return
   end
  end
  if c then attack(s,w,spec,c);return end
  if stage=='normal' and w.omen>=spec.omen.max then posture(s,w,spec,'awaken','WR09');return end
  if stage=='normal' and w.weaponCasts==spec.omen.switchAfter then posture(s,w,spec,'switch','WR08');return end
  w.rest=w.rest-1
  local dx=target(s,e).x-e.x
  if math.abs(dx)>194 and w.rest>0 then
   e.dir=dx>0 and 1 or -1
   body(e,clamp(e.x+e.dir*2,98,862),spec.floorY,stage=='armored' and 144 or 112)
  end
  if w.rest>0 then return end
  if stage=='normal' then
   local list=spec.normalOrders[w.weapon];local i=w.normalIndex[w.weapon]
   start(s,w,spec,list[i])
   w.normalIndex[w.weapon]=i%#list+1;w.weaponCasts=w.weaponCasts+1
  else
   local rules=spec.armor
   if (w.flowerCount==0 and w.sinceFlower>=rules.firstFlowerAfter)
      or (w.flowerCount>0 and w.flowerCount<rules.flowerLimit and w.sinceFlower>=3 and w.armorTime-w.lastFlower>=rules.flowerSpacing) then
    start(s,w,spec,'WR14')
   else
    start(s,w,spec,spec.armorOrder[w.armorIndex])
    w.armorIndex=w.armorIndex%#spec.armorOrder+1;w.sinceFlower=w.sinceFlower+1
   end
  end
 end
 function controller.prepare() end
 function controller.finish(s,w,spec,dt)
  w.remainder=w.remainder+math.min(dt,1/30)*60
  while w.remainder>=1-1e-8 and w.primary.hp>0 do w.remainder=w.remainder-1;tick(s,w,spec) end
  if not s.parties or w.primary.hp<=0 then return end
  for _,a in ipairs(s.actors) do if a.hp>0 then return end end
  clearObjects(s,w);w.cast=nil;w.rechallenge=true;w.primary.invulnerable=true
 end

 local function warnings(spec,c)
  local out={}
  if not c or c.downUntil or c.t>=c.move.recovery then return out end
  for i,win in ipairs(c.move.windows) do
   local lead=c.id=='WR04' and i==2 and 108 or c.id=='WR13' and i==3 and 180 or 0
   if c.t>=lead and c.t<win[2] then
    local b=shape(spec,c,i)
    if b then out[#out+1]={b=b,at=win[1]} end
   end
  end
  return out
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=C.currentWeeklyBoss(s)
  local c=w and spec.controller=='raiden' and w.cast
  if c then
   if (c.id=='WR14' or c.id=='WR15') and c.charges==spec.objects.flowerHits then return c.location end
   for _,warning in ipairs(warnings(spec,c)) do
    local b=warning.b
    if warning.at-c.t<=33 and inside(a,b) then
     local l,r=b.lo-34,b.hi+34
     if l>=20 and (r>940 or a.x-l<r-a.x) then return l end
     if r<=940 then return r end
    end
   end
  end
  if previousAvoid then return previousAvoid(s,a) end
 end
 local ease=C.stygianEase
 local function weaponPose(c)
  if not c or c.downUntil then return 0,0,0,0 end
  local id=c.id
  if id=='WR01' or id=='WR02' or id=='WR03' or id=='WR04'
   or id=='WR10' or id=='WR11' or id=='WR13' or id=='WR15' then
   return C.stygianBeat(c.t,c.move.windows,c.move.recovery)
  end
  return 0,0,0,0
 end
 -- Polearm key poses from the order-43 sheet (6-head redraw, evidence/raiden-weekly-pose-audit.json),
 -- used while the naginata is held. Each sprite's legacy height is its drawn height at bodyHeight 112
 -- (the idle's head top to sole is 116 px, the Childe/Signora height) and its pivot is the sheet's
 -- ground line, so h*legacy/112 keeps one scale and floor. Every cell faces right.
 local function glaivePose(w,c)
  if w.stage=='collapse' then return 'glaive-break' end
  if w.stage=='repair' then return w.stageTick<96 and 'glaive-rise' or 'glaive-lower' end
  if w.stage~='normal' then return 'glaive-lower' end
  if not c then return 'glaive-idle' end
  -- A short down kneels and rises over its last 22 ticks.
  if c.downUntil then return c.downUntil-c.t>22 and 'glaive-break' or 'glaive-rise' end
  local t,id,m=c.t,c.id,c.move
  if t>=m.recovery then return t-m.recovery<30 and 'glaive-lower' or 'glaive-idle' end
  if id=='WR01' then
   -- Sweep, turn the grip over behind the head, sweep back through the second cut, swing the shaft
   -- overhead (final fan cue from 108), last sweep. The blade is in front at every hit (60, 96, 138).
   return t<60 and 'glaive-ready' or t<84 and 'glaive-sweep' or t<96 and 'glaive-turn'
    or t<108 and 'glaive-sweep' or t<138 and 'glaive-spin' or 'glaive-final'
  elseif id=='WR02' then
   -- Crouch, blade overhead through the jump, strike on landing, rise before the late bolt.
   return t<72 and 'glaive-ready' or t<120 and 'glaive-spin' or t<144 and 'glaive-final' or 'glaive-lower'
  elseif id=='WR05' then
   return t<60 and 'glaive-spin' or 'glaive-lower'
  elseif id=='WR07' then
   return t<60 and 'glaive-lower' or t<228 and 'glaive-spin' or 'glaive-final'
  end
  return 'glaive-ready'
 end
 controller.bodyPose=glaivePose
 local function stance(lean,dip,turn)
  if math.abs(lean)+math.abs(dip)+math.abs(turn)<.05 then return end
  return function(u,v)
   local raised=math.min(1,(1-v)*1.36)
   return lean*raised+turn*(u-.5)*raised,dip*math.min(1,(1-v)*1.62)
  end
 end
 -- The armored sprite faces right. Its sword hand is on the lower left,
 -- while the open palms and crystal arm fan out on the right.
 local function giantArmPose(c)
  if not c or c.downUntil then return end
  local id=c.id
  if id~='WR10' and id~='WR11' and id~='WR13' and id~='WR15' then return end
  local function ramp(n) local u=math.max(0,math.min(1,n));return u*u*(3-2*u) end
  local wind,stroke,settle,index=0,0,0,1
  for i,window in ipairs(c.move.windows) do
   local age=c.t-window[1]
   if age<0 then wind=ramp(1+age/(i==1 and 48 or 24));break end
   index=i
   stroke=1-ramp(age/16)
   settle=ramp(age/9)*(1-ramp((age-8)/26))
  end
  if wind+stroke+settle<.005 then return end
  local returning=id=='WR10' and index==2
  local reach=id=='WR11' and 23 or id=='WR15' and 25 or 19
  local dx=(returning and -1 or 1)*(-9*wind+reach*stroke+5*settle)
  local dy=-14*wind+(id=='WR11' and 3 or 15)*stroke+6*settle
  return function(u,v)
   local left=ramp((.52-u)/.31)
   local right=ramp((u-.54)/.32)
   local anchor=1-ramp((v-.69)/.23)
   local sword=left*ramp((v-.20)/.33)*anchor
   local palms=right*ramp(v/.18)*anchor
   return sword*dx+palms*(7*wind-8*stroke),sword*dy+palms*(-11*wind+6*stroke)
  end
 end
 local thrustParts={
  right_warning={
   {'..............', '...31112......', '..21213.......', '.212212.......', '.1244212222222', '.2123223333333', '..114322222223', '..211211233333', '...33333......', '..............'},
   {'............', '............', '............', '............', '222222222212', '3...........', '222222222222', '33333.......', '............', '............'},
   {'..............', '..............', '..............', '........22....', '222222222322..', '.....333244313', '2211111124323.', '........223...', '..............', '..............'},
  },
  right_flash={
   {'................', '................', '.....222112.....', '...312212.......', '..213421........', '.213432111111112', '.113332333333333', '..22432.........', '.212222332322333', '..21243321111112', '..21222213......', '..2222223.......', '................', '................', '................'},
   {'............', '............', '............', '............', '.33333333333', '211111111112', '............', '............', '.33333333333', '211111111112', '............', '............', '............', '............', '............'},
   {'..................', '.......31.........', '.......213........', '......3231........', '.3...313422.......', '3111112443112.....', '..22234444432123..', '.3123444444432123.', '32221234442112....', '322222134223......', '......2231........', '.......122........', '.......21.........', '........3.........', '..................'},
  },
  right_remnant={
   {'.....333......', '...32222......', '..22223.......', '.2333223......', '.2234322222223', '..223423333323', '..2233322.....', '..3222223.....', '..............', '..............'},
   {'.........', '.........', '.........', '.........', '33333332.', '33333332.', '.........', '.........', '.........', '.........'},
   {'........', '........', '........', '.233....', '.34333..', '.24333..', '.23.....', '........', '........', '........'},
  },
  left_warning={
   {'..............', '...21113......', '..21213.......', '.212213.......', '.1344212222223', '.311322.......', '..113322222222', '..2111112.....', '..............', '..............'},
   {'............', '............', '............', '............', '222222222112', '............', '222222222222', '............', '............', '............'},
   {'..............', '..............', '..............', '........223...', '3222222214323.', '..3.3333244423', '3222222224323.', '........223...', '..............', '..............'},
  },
  left_flash={
   {'................', '................', '.....332223.....', '....111112......', '...12321........', '.21243122333333.', '3123432111111112', '.212332.........', '.223332.........', '.211332221111112', '..21333312333333', '..1111112.......', '................', '................', '................'},
   {'............', '............', '............', '............', '............', '222222222222', '333333333333', '............', '............', '322222222222', '32222223333.', '............', '............', '............', '............'},
   {'..................', '........2.........', '.......313........', '.......121........', '......32413.......', '322222134312......', '322212344432123...', '.2124444444443212.', '..22234444432122..', '2111111343112.....', '......22422.......', '.......131........', '.......212........', '........1.........', '..................'},
  },
  left_remnant={
   {'..............', '....2222......', '...2222.......', '.22232........', '3233322333333.', '.2223323333333', '..223333232223', '..2222222.....', '...33333......', '..............'},
   {'.........', '.........', '.........', '.........', '.3333333.', '333333333', '323333323', '.........', '.........', '.........'},
   {'........', '........', '........', '.3......', '.2333...', '.344323.', '.23333..', '.23.....', '........', '........'},
  },
 }
 local thrustColors={
  warning={'#655389','#9475ba','#bca6df','#ded3f4'},
  flash={'#6928a4','#a14fe0','#d99fff','#fff6ff'},
  remnant={'#76568d','#9e77b9','#bb99d1','#dbc5ea'}
 }
 -- Build draw runs once. The three parts share a baseline in the source sheet.
 for _,parts in pairs(thrustParts) do
  for i,rows in ipairs(parts) do
   local part={w=#rows[1],h=#rows,runs={}}
   local previous={}
   for y,row in ipairs(rows) do
    local x,current=1,{}
    while x<=#row do
     local first=x
     local color=row:sub(x,x)
     repeat x=x+1 until x>#row or row:sub(x,x)~=color
     if color~='.' then
      local key=first..':'..x..':'..color
      local run=previous[key]
      if run then run[4]=run[4]+1
      else
       run={first-1,y-1,x-first,1,tonumber(color)}
       part.runs[#part.runs+1]=run
      end
      current[key]=run
     end
    end
    previous=current
   end
   parts[i]=part
  end
 end
 local function drawStraightThrust(paint,c,at,left,right,top,bottom)
  local window=c.move.windows[1]
  local phase=c.t<at and 'warning' or c.t>=window[2]-3 and 'remnant' or 'flash'
  local facing=c.dir>0 and 'right' or 'left'
  local parts,colors=thrustParts[facing..'_'..phase],thrustColors[phase]
  local span=right-left-8
  if span<=0 then return end
  local height=math.min(bottom-top-6,phase=='flash' and 38 or 26)
  -- Keep the fading sparks above the giant's horizontal weapon.
  local y=(top+bottom-height)/2-(phase=='remnant' and 8 or 0)
  local function stamp(part,offset,width)
   for _,r in ipairs(part.runs) do
    local lo=offset+r[1]*width/part.w
    local hi=offset+(r[1]+r[3])*width/part.w
    local x=c.dir>0 and left+4+lo or right-4-hi
    paint(x,y+r[2]*height/part.h,hi-lo,r[4]*height/part.h,colors[r[5]],1)
   end
  end
  local root=math.min(28,span*.2)
  local tip=math.min(phase=='flash' and 39 or 26,span*.25)
  stamp(parts[1],0,root)
  local shaft=span-root-tip
  if phase=='remnant' then
   for i=0,3 do stamp(parts[2],root+shaft*i/4,shaft*.14) end
  else
   stamp(parts[2],root,shaft)
  end
  stamp(parts[3],span-tip,tip)
 end
 local function drawArmReach(f,s,c,b,at)
  -- The outline is the exact box area() tests. Arm casts show it for the whole tell;
  -- the weapon casts and WR06's low wave show it from 60 ticks before the window.
  local arm=c.id=='WR10' or c.id=='WR11' or c.id=='WR13'
  local active=c.t>=at
  if not arm and c.t<at-60 then return end
  local left,right=math.max(0,b.lo),math.min(960,b.hi)
  local top,bottom=b.y-b.h,b.y+6
  if right<=left then return end
  local function paint(x,y,w,h,color,opacity)
   f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=w,h=h,color=color,opacity=opacity}
  end
  local ink=active and '#ebcfff' or '#adbbff'
  local alpha=active and .91 or .53
  paint(left,top,right-left,2,ink,alpha)
  paint(left,top,2,bottom-top,ink,alpha)
  paint(right-2,top,2,bottom-top,ink,alpha)
  paint(left,bottom-2,right-left,2,ink,alpha)
  if not arm then return end
  if c.key=='WR11' then
   drawStraightThrust(paint,c,at,left,right,top,bottom)
   return
  end
  -- Keep the center open; the packed foreground raster does not alpha-blend.
  -- The sword tip, backstroke and impact column stay inside the marked reach.
  if not active then return end
  local center=(left+right)/2
  local phase=math.min(1,(c.t-at+.5)/9)
  if c.id=='WR13' and at==c.move.windows[3][1] then
   for i=0,7 do
    local zigzag=i%4<2 and -1 or 1
    local x=center+zigzag*(6+7*phase)+i*.6
    paint(x,top+3+i*(b.h-8)/8,6,(b.h-8)/8,'#e2c5ff',1)
   end
  else
   for i=0,8 do
    local u=(i+.5)/9
    local stride=(right-left-8)/9
    local rise=.24+.43*math.sin(math.pi*u)
    if c.id=='WR13' or c.key=='WR11.sweep' then rise=.20+.57*u end
    if at~=c.move.windows[1][1] then rise=1-rise end
    local x=c.dir>0 and left+4+i*stride or right-4-(i+1)*stride
    local y=bottom-8-b.h*rise
    paint(x,y,stride,math.max(2,5-3*u),'#dbb1ff',1)
    if math.abs(phase-u)<.23 then paint(x,y-3,stride,2,'#fff1ff',1) end
   end
  end
 end
 local function drawEyeReach(f,s,c,x,y)
  local window=c.move.windows[1]
  if c.t>=window[2] then return end
  local firing=c.t>=window[1]
  local top,bottom=y-176,y+6
  local left,right=x-88,x+88
  local color=firing and '#f4d6ff' or '#bfa4ee'
  local function line(x1,y1,w,h)
   f.draws[#f.draws+1]={kind='rect',x=x1-s.camera,y=y1,w=w,h=h,color=color}
  end
  if not firing then
   line(left,top,15,2);line(left,top,2,12)
   line(right-15,top,15,2);line(right-2,top,2,12)
   return
  end
  line(left,top,right-left,2);line(left,bottom-2,right-left,2)
  line(left,top,2,bottom-top);line(right-2,top,2,bottom-top)
  for i=0,7 do
   local offset=i%4<2 and -5 or 5
   line(x+offset-3,top+4+i*19,6,19)
  end
 end
 local function drawWaveReach(f,s,p,y)
  local left=math.max(0,p.drawX-24)-s.camera
  local right=math.min(960,p.drawX+24)-s.camera
  local width=right-left
  if width<=0 then return end
  local edge=math.min(width,2)
  local top=y-54
  local function line(x1,y1,w,h)
   f.draws[#f.draws+1]={kind='rect',x=x1,y=y1,w=w,h=h,color='#dfbfff'}
  end
  line(left,top,width,2);line(left,y+4,width,2)
  line(left,top,edge,60);line(right-edge,top,edge,60)
 end
 function controller.observe(f,s,w,spec,mode,profile)
  local b,e,c,stage=f.weeklyBoss,w.primary,w.cast,w.stage
  local gestures={switch='持ち替え',awaken='悪曜の顕現',collapse='悪曜装甲の崩壊',repair='修復と再始動'}
  local cards={switch='WR08',awaken='WR09',collapse='WR16',repair='WR17'}
  local armor=stage=='armored' or stage=='awaken' and w.stageTick>=120
  b.x,b.y,b.raidenStage=e.x,e.y,stage
  b.formName=armor and '悪曜' or w.weapon==1 and '薙刀' or '刀'
  b.label=c and (c.downUntil and '短いダウン' or c.move.title) or gestures[stage] or '構え'
  b.damageable=e.hp>0 and not e.underground and not e.invulnerable
  b.move=c and c.id or cards[stage];b.moveTick=c and c.t or w.stageTick
  local armorMeter=armor or stage=='collapse' or stage=='repair' and w.stageTick<spec.moves.WR17.recovery
  b.raidenMeter={name=armorMeter and '装甲' or '凶運',value=armorMeter and w.armor or w.omen}
  b.down=stage=='collapse' and math.max(0,spec.moves.WR16.total-math.max(spec.moves.WR16.recovery,w.stageTick)) or nil
  if c and (c.id=='WR14' or c.id=='WR15') then
   local active=actor(s)
   b.flower={x=c.location,value=c.charges or 0,max=spec.objects.flowerHits,limit=c.id=='WR14' and math.max(0,spec.objects.flowerLockout-c.t) or 0,
     ready=c.opened~=nil and c.t<spec.objects.flowerLockout,
     protected=c.charges==spec.objects.flowerHits and (c.id=='WR14' or c.t<spec.objects.flowerProtectUntil),
     inside=inDome(active,c.location,spec),slashResult=c.slashResults and c.slashResults[active]}
   local flower=b.flower
   if c.id=='WR15' and c.t<c.move.windows[1][1] then flower.slashIn=c.move.windows[1][1]-c.t end
   if flower.protected and not flower.inside and active.hp>0 then
    local delta=c.location-active.x
    local radius=spec.objects.flowerRadius
    flower.approach=delta< -radius and 'left' or delta>radius and 'right' or 'ground'
   end
  end
  if e.hp<=0 then return end
  local function rect(x,y,wid,h,color,opacity)
   f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=wid,h=h,color=color,opacity=opacity}
  end
  local function label(x,y,value,color)
   f.draws[#f.draws+1]={kind='text',x=x-s.camera,y=y,text=value,color=color,size=15}
  end
  local function edge(x,y,width,color)
   local left,right=math.max(0,x),math.min(960,x+width)
   if right<=left then return end
   rect(left,y,right-left,6,dark);rect(left,y-5,right-left,3,color)
  end
  local y=spec.floorY
  b.warnings={}
  for _,hint in ipairs(warnings(spec,c)) do
   drawArmReach(f,s,c,hint.b,hint.at)
   edge(hint.b.lo,hint.b.y-4,hint.b.hi-hint.b.lo,c.t>=hint.at and purple or pale)
   if c and (c.id=='WR01' or c.id=='WR02' or c.id=='WR03' or c.id=='WR04') and c.t>=hint.at then
    local mid=(hint.b.lo+hint.b.hi)/2
    rect(hint.b.lo+4,hint.b.y-hint.b.h*.58,math.max(8,hint.b.hi-hint.b.lo-8),6,purple,.78)
    if c.t<hint.at+3 then rect(mid-28,hint.b.y-hint.b.h*.58+1,56,4,'#ffffff',.95) end
   end
   b.warnings[#b.warnings+1]={lo=hint.b.lo,hi=hint.b.hi,y=hint.b.y,h=hint.b.h,starts=hint.at}
  end
  if c and c.id=='WR06' and not c.downUntil then
   -- The low wave under the shades: same box as attack(), gone once the true body is found.
   for _,win in ipairs(c.move.windows) do
    if c.t<win[2] then drawArmReach(f,s,c,shadeWave(y),win[1]) end
   end
  end
  if c and c.posts and c.t<486 then
   for i,x in ipairs(c.posts) do
    local pulse=c.move.launches[i]-c.t
    local last=c.move.launches[4]-c.t
    local armed=pulse>=0 and pulse<=60 or last>=0 and last<=60
    rect(x-9,y-67,18,63,dark);rect(x-4,y-70,8,48,armed and pale or purple)
    if armed then edge(x-36,y-3,72,pale) end
   end
  end
  if c then
   for _,p in ipairs(c.waves) do
    drawWaveReach(f,s,p,y)
    rect(p.drawX-24,y-9,48,8,dark);rect(p.drawX-12,y-36,24,5,purple);rect(p.drawX-5,y-51,10,15,pale)
   end
  end
  if not e.underground then
   local wind,hit,settle,beat=weaponPose(c)
   local t=w.stageTick
   local falling=stage=='collapse' and ease(t/48) or 0
   local fading=stage=='collapse' and ease((t-18)/30) or 1
   if armor or fading<1 then
    local h=166+(not c and math.floor(2*math.sin(w.clock/20)+.5) or 0)
    local pose=giantArmPose(c) or stance(14*wind-31*hit+11*settle,12*wind-11*hit+62*falling,10*hit-21*falling)
    local alpha=not armor and 1-fading or nil
    local art=C.raidenWeeklyArt.armored
    if pose then C.drawBossPose(f,art,e.x-s.camera,e.y,h,mode,profile,pose,alpha,5,e.dir>0)
    else C.drawFieldDisplayArt(f,art,e.x-s.camera,e.y,h,mode,profile,e.dir>0,nil,nil,alpha) end
   end
   if not armor and fading>0 then
    local kneeling=stage=='collapse' and falling or stage=='repair' and (1-ease(t/96)) or 0
    if c and c.downUntil then kneeling=ease((c.downUntil-c.t)/22) end
    -- bodyHeight 112 draws every pose's legacy grid at its own size; artHeight is the opening idle.
    local full=spec.bodyHeight or spec.artHeight
    local reverse=beat==2 and -1 or 1
    local alpha=fading<1 and fading or nil
    if w.weapon==1 then
     -- The naginata is part of the sheet pose; the kneeling and rising cells carry the down.
     b.pose=glaivePose(w,c)
     local art=C.raidenWeeklyArt[b.pose]
     C.drawTallerHumanArt(f,art,e.x-s.camera,e.y,full*art.profiles.legacy.height/112,mode,profile,
      e.dir<0,alpha,w.clock/60)
    else
     -- The sword form keeps the bent idle and the code sword: normal is the order-43 idle with the
     -- naginata cleared, and heldArt's grip is its right fist.
     local h=full-(full-96)*kneeling
     local pose=stance(-10*wind+19*hit-5*settle+7*kneeling,8*wind-5*hit+9*kneeling,8*hit*reverse)
     b.pose='normal'
     local normal=C.raidenWeeklyArt.normal
     h=h*normal.profiles.legacy.height/112
     C.drawTallerHumanArt(f,normal,e.x-s.camera,e.y,h,mode,profile,e.dir<0,alpha,w.clock/60,pose)
     local polearm=spec.openingPose.heldArt
     local dx,dy=0,0
     if pose then
      dx,dy=pose((normal.anchorX or .5)+polearm.gripX*normal.box[4]/normal.box[3],1-polearm.gripY)
     end
     local handX,handY=e.x+e.dir*(h*polearm.gripX+dx),e.y-h*polearm.gripY+dy
     local pitch=.56*hit*reverse-.36*wind+.24*settle+.54*kneeling
     local lowering=1-.42*hit-.38*kneeling
     for i=0,6 do rect(handX-4+e.dir*i*(3+4*pitch),handY-i*4*lowering,8,8,i>4 and pale or dark,alpha) end
    end
   end
  end
  local shade=c and c.id=='WR06' and nearestShade(s,w)
  b.targets={}
  for _,obj in ipairs(w.objects) do
   if obj.hp>0 and obj.kind=='eye' then
    b.targets[#b.targets+1]={kind='eye',x=obj.x,charges=obj.charges}
    drawEyeReach(f,s,c,obj.x,y)
    edge(obj.x-88,y-4,176,pale);rect(obj.x-23,y-50,46,20,dark);rect(obj.x-9,y-46,18,12,purple)
    for i=1,obj.charges do rect(obj.x-23+i*9,y-58,6,6,pale) end
   elseif obj.hp>0 and obj.kind=='shade' then
    b.targets[#b.targets+1]={kind='shade',x=obj.x,selected=obj==shade,
     clue=c.t>=spec.objects.shadeClue and (obj.index==c.correct and '╳' or '／') or nil}
    local normal=C.raidenWeeklyArt.normal
    -- The shades keep their old size relative to the body (106 of 126).
    C.drawTallerHumanArt(f,normal,obj.x-s.camera,y,normal.profiles.legacy.height*106/126,mode,profile,
     obj.x>480,.58,w.clock/60)
    if c.t>=spec.objects.shadeClue then
     if c.t<spec.objects.shadeClue+30 then
      for k=-2,2 do
       rect(obj.x+k*8-2,y-64-k*8,5,5,pale)
       if obj.index==c.correct then rect(obj.x+k*8-2,y-64+k*8,5,5,pale) end
      end
     end
     label(obj.x,y-118,obj.index==c.correct and '╳' or '／',pale)
    end
    if shade==obj then edge(obj.x-33,y-3,66,'#ffe7a1') end
   end
  end
  if b.flower then
   local flower=b.flower;local x=flower.x
   if c.flower or c.id=='WR15' then
    rect(x-4,y-43,8,41,dark);rect(x-19,y-51,38,15,purple);rect(x-7,y-57,14,27,pale)
    for i=1,flower.max do rect(x-30+i*9,y-68,7,6,i<=flower.value and pale or dark) end
   end
   if flower.protected then
    local r=spec.objects.flowerRadius
    -- Every mark's outer corner lies on inDome's ellipse (the rim and the top mark sit
    -- 1px inside), so the marked dome is never larger than the protected one.
    edge(x-r+1,y-4,r*2-2,'#b6f6eb')
    for i=0,24 do
     local angle=math.pi*i/24
     local h=math.max(126*math.sin(angle),7)
     local half=r*math.sqrt(math.max(0,1-(h/126)^2))
     if half<5 then rect(x-5,y-h+1,10,7,'#b6f6eb')
     else rect(i<12 and x+half-10 or x-half,y-h,10,7,'#b6f6eb') end
    end
    label(x,y-145,'花蕊の保護域','#b6f6eb')
   end
   if c.id=='WR15' and c.t<90 then
    -- The cut resolves on one tick (the first of its window): attack colour on that
    -- tick only, then a purple afterimage.
    local at=c.move.windows[1][1]
    for i=1,34 do rect(930-i*23,60+i*10,23,11,c.t<at and dark or c.t==at and pale or purple) end
   end
  end
 end
 return controller
end
