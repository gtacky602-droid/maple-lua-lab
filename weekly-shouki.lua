return function(C)
 local controller={}
 local avoid=C.aiAvoidTarget
 local clamp=function(x,lo,hi) return math.max(lo,math.min(hi,x)) end
 local colors={pyro='#ff9469',cryo='#a1daf7',electro='#caa3fc',anemo='#91e3cb',hydro='#87c6ff',charge='#b9f2a9',gold='#f5d794'}


 -- Keep the shield HUD transition independent of the torso-only illustration.
 local function armorPhase(w)
  return w.stage~='p1' and w.stage~='overload' and (w.stage~='rise' or w.stageTick>=120)
 end
 local function actor(s) return s.actors[s.active] end
 local function weakKeys() return setmetatable({},{__mode='k'}) end
 local function ownEvent(s,w,key,owner,v) C.combatEvent(s,'shouki:'..key,owner or 0,w.primary.id,v or 0) end
 local function event(s,w,key,owner,v)
  for _,party in ipairs(s.parties or {s}) do ownEvent(party,w,key,owner,v) end
 end
 local function actorParty(s,a) return s.actorOwners and s.actorOwners[a] or s end
 local function target(s,x)
  local best,distance
  for _,party in ipairs(s.parties or {s}) do
   local a=actor(party);local dx=math.abs(a.x-x)
   if a.hp>0 and (not distance or dx<distance) then best,distance=a,dx end
  end
  return best,distance
 end
 local function contribution(s,w,id)
  if s.coop then C.coopContact(s,w.primary,id) end
 end
 local function body(e,x,y,h) e.x,e.y,e.hitTop,e.hitBottom=x,y,y-h,y end
 local function band(x,r,y,h) return {lo=x-r,hi=x+r,y=y,h=h} end
 local function inside(a,b)
  return a.hp>0 and a.x>=b.lo and a.x<=b.hi and a.y<=b.y+5 and a.y>=b.y-b.h
 end
 local function remove(s,e)
  for i=#s.enemies,1,-1 do if s.enemies[i]==e then table.remove(s.enemies,i) end end
 end
 local function clearParts(s,list)
  for _,e in ipairs(list or {}) do remove(s,e) end
 end
 local function addPart(s,spec,id,x,height,contact)
  local e={id=spec.entity+id,custom=true,boss=true,noRewards=true,weeklyPart=true,hp=1,maxhp=1,warning=0,respawn=math.huge,
    onCastContact=contact}
  body(e,x,spec.floorY,height);s.enemies[#s.enemies+1]=e
  return e
 end
 local function releaseAim(w)
  w.aim=nil;w.shot=nil
 end
 local function cleanupCast(s,w,keepEnv)
  clearParts(s,w.targets);w.targets={};w.cast=nil
  if not keepEnv then w.floors={};w.blocks={};w.floorClock=weakKeys() end
  w.windUntil=0;w.healUntil=0;w.assists=weakKeys();releaseAim(w)
 end
 local function posture(s,w,spec,name,card)
  cleanupCast(s,w,name=='overload')
  w.stage=name;w.phase=name;w.stageTick=0;w.rest=spec.restTicks
  local lock=name=='rise' or name=='trial' or name=='failure' or name=='collapse' or name=='overload'
  w.primary.invulnerable=lock;w.primary.noAutoTarget=lock
  if name~='p1' and name~='overload' then clearParts(s,w.hands);w.hands={} end
  for _,e in ipairs(w.hands) do e.invulnerable=lock;e.noAutoTarget=lock end
  body(w.primary,spec.center,spec.floorY,name=='p1' and 138 or 165)
  w.lastSupply=w.clock
  if card then event(s,w,card) end
 end
 local function charge(w,spec,n) w.charge=math.min(spec.charge.max,w.charge+n) end
 local function addBlock(s,w,spec,value,avoidX)
  local y=spec.floorY
  local best,dist=nil,math.huge
  for _,x in ipairs({128,183,351,609,777,832}) do
   local safe=math.abs(x-(avoidX or w.primary.x))>=75
   for _,f in ipairs(w.floors) do if math.abs(x-f.x)<f.width/2+25 then safe=false end end
   for _,b in ipairs(w.blocks) do if math.abs(x-b.x)<45 then safe=false end end
   local _,dx=target(s,x);dx=dx or math.abs(x-w.primary.x)
   if safe and dx<dist then best,dist=x,dx end
  end
  if not best then return end
  if #w.blocks>=spec.charge.maxBlocks then table.remove(w.blocks,1) end
  w.serial=w.serial+1
  w.blocks[#w.blocks+1]={x=best,y=y,value=value,id=w.serial,expires=w.clock+spec.charge.blockTtl}
  w.lastSupply=w.clock;event(s,w,'WN18:supply',0,value)
 end
 local function hasSafeBand(floors,left,right,minBand)
  local segs={}
  for _,f in ipairs(floors) do segs[#segs+1]={f.x-f.width/2,f.x+f.width/2} end
  table.sort(segs,function(a,b) return a[1]<b[1] end)
  local cursor,best=left,0
  for _,seg in ipairs(segs) do
   if seg[1]>cursor then best=math.max(best,seg[1]-cursor) end
   if seg[2]>cursor then cursor=seg[2] end
  end
  if right>cursor then best=math.max(best,right-cursor) end
  return best>=minBand
 end
 local function addFloor(w,spec,x,width,element,ttl)
  local margin=spec.hazards.floorMargin
  x=clamp(x,width/2+margin,960-width/2-margin)
  local nextFloors={}
  for _,f in ipairs(w.floors) do
   if math.abs(x-f.x)>=(width+f.width)/2 then nextFloors[#nextFloors+1]=f end
  end
  if #nextFloors>=spec.hazards.cap then table.remove(nextFloors,1) end
  nextFloors[#nextFloors+1]={x=x,width=width,element=element,expires=w.clock+ttl}
  if not hasSafeBand(nextFloors,margin,960-margin,1.2*88) then return end
  w.floors=nextFloors
 end
 local function environment(s,w,spec)
  for i=#w.blocks,1,-1 do
   local b=w.blocks[i]
   if w.clock>=b.expires then table.remove(w.blocks,i)
   elseif w.charge<spec.charge.max then
    for _,party in ipairs(s.parties or {s}) do
     local a=actor(party)
     if not party.auto and a.hp>0 and math.abs(a.x-b.x)<=spec.charge.collectRange and math.abs(a.y-b.y)<26 then
      charge(w,spec,b.value);table.remove(w.blocks,i);ownEvent(party,w,'WN18:collected',a.id,b.id);break
     end
    end
   end
  end
  for i=#w.floors,1,-1 do if w.clock>=w.floors[i].expires then table.remove(w.floors,i) end end
  for _,a in ipairs(s.actors) do
   local party=actorParty(s,a)
   if a.hp>0 and w.clock>=(w.floorClock[a] or 0) and a.ground and math.abs(a.y-spec.floorY)<5 then
    for _,f in ipairs(w.floors) do if math.abs(a.x-f.x)<f.width/2 then
     w.floorClock[a]=w.clock+spec.hazards.interval
     if C.damageActor(party,a,spec.hazards.damage,{id=w.primary.id,x=f.x,y=spec.floorY,damageElement=f.element},false,false,'WN18:floor')>0 then
      ownEvent(party,w,'WN18:floor-hit',a.id)
     end
     break
    end end
   end
   if w.clock<w.healUntil and w.clock>=w.healNext and math.abs(a.x-557)<=84 and math.abs(a.y-spec.floorY)<72 then
    local amount=C.healActor(party,a,spec.charge.healPulse)
    if amount>0 then ownEvent(party,w,'WN06:healed',a.id,amount) end
   end
   if w.clock<w.windUntil and w.wasGround[a] and not a.ground and a.vy<-300 and math.abs(a.x-230)<=72
      and a.hp>0 and a.id==party.active and not party.auto then
    a.vy=math.min(a.vy,-790);ownEvent(party,w,'WN06:lift',a.id)
   end
  end
  if w.clock<w.healUntil and w.clock>=w.healNext then w.healNext=w.clock+60 end
  if (w.stage=='p1' or w.stage=='p2') and w.charge<spec.charge.max and w.clock>=w.lastSupply+spec.charge.replenish then
   -- A reachable existing block already provides the supply.
   if #w.blocks==0 then addBlock(s,w,spec,50) end
   w.lastSupply=w.clock
  end
 end
 local function deviceNear(s,w,spec)
  if w.stage~='p1' then return nil end
  local a=actor(s)
  if a.hp<=0 or math.abs(a.y-spec.floorY)>30 then return nil end
  for _,d in ipairs(spec.devices) do if math.abs(a.x-d.x)<=spec.charge.deviceRange then return d end end
 end
 local function device(s,w,spec,d)
  local rule=spec.charge
  if w.charge<rule.max or w.clock<(w.deviceCd[d.id] or 0) then return end
  w.charge=0;w.deviceCd[d.id]=w.clock+rule.deviceCd
  event(s,w,'WN06:'..d.id,s.active)
  if d.id=='pyro' or d.id=='cryo' then
   local opposite=d.id=='pyro' and 'cryo' or 'pyro'
   for i=#w.floors,1,-1 do if w.floors[i].element==opposite then table.remove(w.floors,i) end end
  elseif d.id=='anemo' then w.windUntil=w.clock+rule.fieldDuration
  elseif d.id=='hydro' then w.healUntil=w.clock+rule.fieldDuration;w.healNext=w.clock+1
  else
   local other=d.id=='left' and 'right' or 'left'
   w.suppressed[d.id]=w.clock+rule.suppression
   if w.clock<(w.suppressed[other] or 0) then
    posture(s,w,spec,'overload','WN07');w.suppressed={}
    w.deviceCd[d.id]=w.clock+rule.pairCd;w.deviceCd[other]=w.clock+rule.pairCd
   end
  end
 end
 local function manual(s,w,cast,since)
  local now=s.coop and s.coop.weeklySlot==w and s.coop.time or s.t
  return cast.playerInputAt and not cast.reaction and not cast.growthAI and s.t-cast.playerInputAt<=now-since+1e-8
 end
 local function shieldHit(s,w,spec,cast)
  local rule=spec.charge
  local a=s.actors[cast.id]
  if not a or cast.reaction or w.shieldSpent[cast] or w.clock<(w.shieldOwners[a] or -math.huge)+rule.hitInterval then return false end
  w.shieldSpent[cast]=true;w.shieldOwners[a]=w.clock
  w.shield=math.max(0,w.shield-1);event(s,w,'WN18:guard-hit',cast.id,w.shield)
  contribution(s,w,cast.id)
  return true
 end
 local function contact(s,w,spec,cast,mult,color,element)
  local e=w.primary
  if e.hp<=0 or e.invulnerable then return false end
  if w.stage=='p2' and w.shield>0 then return shieldHit(s,w,spec,cast) end
  if w.stage=='p2' and w.needTrial then return false end
  local r=C.enemyResistance(cast,e,element)
  if r>=1 then return false end
  local amount,critical=C.enemyHitDamage(s,cast,e,mult,element,r)
  local minHp=(w.stage=='p1' or w.stage=='overload') and spec.p2Hp or 0
  amount=math.min(e.hp-minHp,amount)
  if amount<=0 then return false end
  s.hits=s.hits+1;s.damage=s.damage+amount
  C.combatNumber(s,e,critical and amount..'!' or amount,color)
  C.combatEvent(s,'hit',cast.id,e.id,amount,cast.key)
  local last=s.events[#s.events];last.element=element;last.critical=not not critical;last.reaction=cast.reaction or false
  contribution(s,w,cast.id)
  if e.hp==amount then C.defeatEnemy(s,e,cast.id);return true end
  e.hp=e.hp-amount
  if minHp>0 and e.hp==minHp then
   posture(s,w,spec,'rise','WN08');w.suppressed={};w.deviceCd={}
   e.aura=nil;e.applicationClocks=nil;e.burning=nil
  elseif C.afterElementHit then
   C.afterElementHit(s,cast,e,cast.applicationElement or element,element,amount)
  end
  return true
 end
 function controller.spawn(s,w,spec)
  w.clock=0;w.remainder=0;w.charge=0;w.shield=0;w.serial=0
  w.hands={};w.targets={};w.deviceCd={};w.suppressed={}
  w.index=1;w.elementIndex=0;w.needTrial=true;w.trialCasts=0;w.trialLeftAt=nil;w.trialFailed=false;w.trialResult=nil
  w.autoAt=nil;w.shieldSpent=weakKeys();w.shieldOwners=weakKeys();w.wasGround=weakKeys()
  posture(s,w,spec,'p1');w.rest=spec.noticeTicks
  w.primary.onCastContact=function(state,cast,_,mult,color,element) return contact(state,w,spec,cast,mult,color,element) end
 end
 function controller.attach(s,w,spec)
  remove(s,w.primary);s.enemies[#s.enemies+1]=w.primary
  clearParts(s,w.hands);w.hands={}
  if w.stage=='p1' then
   for i,x in ipairs({347,613}) do
    local e=addPart(s,spec,i,x,113,w.primary.onCastContact)
    e.sharedHealth=w.primary;e.noAutoTarget=true
    w.hands[#w.hands+1]=e
   end
  end
  s.grappleNodes={};s.selectedGrapple=nil
  for _,a in ipairs(s.actors) do a.grapple=nil end
 end
 function controller.cleanup(s,w)
  cleanupCast(s,w);clearParts(s,w.hands);w.hands={}
  remove(s,w.primary);w.primary.underground=true;w.charge=0;w.trialResult=nil
 end
 function controller.leaveCoop(s,w)
  w.assists[s]=nil
  local q=w.aim
  if q and q.party==s and not q.fired then releaseAim(w) end
 end
 local function armSuppressed(w,i)
  return w.clock<(w.suppressed[i==1 and 'left' or 'right'] or 0)
 end
 local function locate(s,w,spec,c)
  local e=w.primary;local a=target(s,e.x) or e
  local id=c.id
  c.origin=e.x;c.dir=a.x>=e.x and 1 or -1;c.target=clamp(a.x,122,838)
  if id=='WN01' then
   if armSuppressed(w,c.dir<0 and 1 or 2) then c.dir=-c.dir;c.target=960-c.target end
  elseif id=='WN12' then c.finish=clamp(e.x+c.dir*352,132,828)
  elseif id=='WN13' then c.upper=a.y<=410
  elseif id=='WN10' then c.lanes={-30,-57,-86,-42,-126} end
 end
 local function castShape(spec,c,i)
  local y=spec.floorY
  if c.id=='WN01' then return i==1 and band(c.target,79,y,126) or band(480+c.dir*155,132,y,105)
  elseif c.id=='WN02' then return band(({240,720,480})[i],44,y,106)
  elseif c.id=='WN04' then return {lo=104,hi=856,y=i==1 and y or y-128,h=i==1 and 57 or 74}
  elseif c.id=='WN05' then return {lo=128,hi=832,y=y,h=106}
  elseif c.id=='WN09' then return band(clamp(c.target+(i==1 and -75 or 75),124,836),105,y,75)
  elseif c.id=='WN11' then return band(clamp(c.target+(i-2)*112,110,850),40,y,88)
  elseif c.id=='WN12' then
   local finish=c.finish or c.origin
   return {lo=math.min(c.origin,finish)-48,hi=math.max(c.origin,finish)+48,y=y,h=107}
  elseif c.id=='WN13' then
   if i==2 then return {lo=100,hi=860,y=c.upper and y-120 or y,h=76} end
   local x=c.origin+c.dir*310
   return {lo=math.min(c.origin,x),hi=math.max(c.origin,x),y=y-26,h=65}
  end
 end
 local function elementFor(c,i)
  if c.id=='WN11' then return ({'pyro','cryo','hydro'})[i] end
  if c.id=='WN13' and i==1 then return 'hydro' end
  return c.element
 end
 local function damage(s,w,spec,c,i,b,element,result)
  local hit=c.hits[i]
  if not hit then hit={};c.hits[i]=hit end
  for _,a in ipairs(s.actors) do
   if inside(a,b) and not hit[a] then
    hit[a]=true
    local party=actorParty(s,a)
    local dealt=C.damageActor(party,a,c.move.damage,{id=w.primary.id,x=(b.lo+b.hi)/2,y=b.y,damageElement=element},true,true,c.id)
    if result then result[a]=dealt end
    if dealt>0 then
     ownEvent(party,w,c.id..':hit',a.id,i)
    end
   end
  end
 end
 local function begin(s,w,spec,id)
  local c={id=id,t=0,move=spec.moves[id],hits={},shots={}}
  if id=='WN01' then w.elementIndex=w.elementIndex+1 end
  c.element=id=='WN01' and (w.elementIndex%2==1 and 'pyro' or 'cryo') or
    id=='WN03' and 'anemo' or id=='WN12' and 'cryo' or 'electro'
  locate(s,w,spec,c)
  w.cast=c;w.phase='tell'
  event(s,w,id)
 end
 local function launch(s,w,spec,c,i)
  local swirl=c.id=='WN03'
  local y=spec.floorY+(swirl and -27 or c.lanes[i])
  c.shots[#c.shots+1]={x=c.origin,y=y,dir=c.dir,start=c.t,radius=swirl and 30 or 12,
    speed=(swirl and 176 or 440)/60,group=i}
  event(s,w,c.id..':launch',0,i)
 end
 local function runCast(s,w,spec,c)
  c.t=c.t+1
  local id,t,e=c.id,c.t,w.primary
  for i,at in ipairs(c.move.locks) do if at==t then locate(s,w,spec,c);event(s,w,id..':lock',0,i) end end
  if id=='WN12' and t>=84 and t<=126 then
   local q=(t-84)/42;body(e,c.origin+(c.finish-c.origin)*q,spec.floorY,165)
  end
  w.phase=t>=c.move.recovery and 'recovery' or 'tell'
  for i,win in ipairs(c.move.windows) do
   if t>=win[1] and t<win[2] then
    local b=castShape(spec,c,i)
    if id=='WN12' then b=band(e.x+c.dir*35,57,spec.floorY,106) end
    if id~='WN02' or i==3 or not armSuppressed(w,i) then
     w.phase='active';damage(s,w,spec,c,i,b,elementFor(c,i))
     if w.cast~=c then return end
    end
   end
  end
  for i,at in ipairs(c.move.launches) do if at==t then launch(s,w,spec,c,i) end end
  for i=#c.shots,1,-1 do
   local p=c.shots[i];local age=t-p.start
   p.drawX=p.x+p.dir*p.speed*age
   if age>=c.move.ttl or p.drawX<-32 or p.drawX>992 then table.remove(c.shots,i)
   else
    damage(s,w,spec,c,p.group,band(p.drawX,p.radius,p.y+p.radius,p.radius*2+45),c.element)
    if w.cast~=c then return end
   end
  end
  for i,at in ipairs(c.move.floors) do if at==t then
   if id=='WN01' then addFloor(w,spec,480+c.dir*155,141,c.element,c.move.floorTtl)
   elseif id=='WN11' then addFloor(w,spec,clamp(c.target+(i-2)*112,110,850),80,i==1 and 'pyro' or 'cryo',c.move.floorTtl)
   elseif id=='WN12' then addFloor(w,spec,(c.origin+c.finish)/2,176,'cryo',c.move.floorTtl) end
  end end
  if (id=='WN01' and t==204) or (id=='WN05' and t==270) then addBlock(s,w,spec,100,c.target)
  elseif id=='WN11' and t==276 then addBlock(s,w,spec,50);addBlock(s,w,spec,50) end
  if t<c.move.total then return end
  if id~='WN01' and id~='WN05' and id~='WN11' then addBlock(s,w,spec,50) end
  if w.stage=='p2' and w.shield==0 then w.trialCasts=w.trialCasts+1 end
  w.cast=nil;w.phase='available';w.rest=spec.restTicks
 end
 local function targets(s,w,spec)
  w.trialOpened=s.t
  for i,x in ipairs(spec.trial.positions) do
   local function accepted(state,cast)
    if w.stage~='trial' then return false end
    if manual(state,w,cast,w.trialOpened) then return true end
    local assist=w.assists[state]
    return assist and assist.index==i and not state.auto and cast.id~=state.active and not cast.reaction and
     (cast.growthAI or state.growthAIActor==cast.id) and cast.startedAt and cast.startedAt>=assist.at
   end
   local e=addPart(s,spec,9+i,x,52,function(state,cast,obj)
    if not accepted(state,cast) or obj.charged[cast] then return false end
    obj.charged[cast]=true;obj.charges=obj.charges-1
    contribution(state,w,cast.id)
    event(state,w,'WN15:hit',cast.id,obj.index)
    if obj.charges==0 then
     obj.hp=0;remove(state,obj);w.trialLeft=w.trialLeft-1
     for party,assist in pairs(w.assists) do if assist.index==i then w.assists[party]=nil end end
     charge(w,spec,spec.trial.reward)
     event(state,w,'WN15:destroyed',cast.id,obj.index)
    end
    return true
   end)
   e.index=i;e.charges=spec.trial.hits;e.charged=weakKeys()
   e.acceptsAutoTarget=function(state,a)
    local assist=w.assists[state]
    return assist and assist.index==i and a.id~=state.active and not state.auto
   end
   e.acceptsCast=function(cast,state) return accepted(state,cast) end
   w.targets[#w.targets+1]=e
  end
 end
 local function canAim(w,spec)
  return w.stage=='p2' and w.shield>0 or w.stage=='trial' and w.stageTick>=60 and w.trialLeft==0 and
    w.stageTick+spec.trial.minimumFireTime<=spec.trial.deadline
 end
 function controller.interact(s,w,spec,key)
  local a=actor(s)
  if a.hp<=0 then return false,'actor_down' end
  if s.auto then return false,'auto' end
  local q=w.aim
  local owns=q and q.party==s and q.actor==a
  local option=key:match('^encounter_target:(%w+)$')
  if w.stage=='trial' and option and option:match('^pod[1-4]$') then
   local index=tonumber(option:sub(4))
   local selected=w.targets[index]
   if not selected or selected.hp<=0 then return false,'target_invalid' end
   local assist=w.assists[s]
   w.assists[s]=(not assist or assist.index~=index) and {index=index,at=s.t} or nil
   ownEvent(s,w,'WN15:assist',a.id,w.assists[s] and index)
   return true
  end
  if key=='encounter_cancel' then
   if owns and not q.fired then releaseAim(w);ownEvent(s,w,'WN14:cancel',a.id);return true end
   return false,'condition_unmet'
  end
  if key=='encounter_interact' and w.stage=='p1' then
   local d=deviceNear(s,w,spec)
   if d then device(s,w,spec,d);return true end
   return false,'condition_unmet'
  end
  if key=='encounter_interact' and not q and canAim(w,spec) and w.charge==spec.charge.max then
   w.aim={owner=a.id,actor=a,party=s,slot=s.coopMember and s.coopMember.id,started=w.clock,target='core'}
   ownEvent(s,w,'WN14:reserve',a.id)
   return true
  elseif owns and not q.confirmed then
   if option=='left' or option=='core' or option=='right' then q.target=option;return true
   elseif key=='encounter_confirm' and canAim(w,spec) then
    q.confirmed=true;q.tick=0;ownEvent(s,w,'WN14',a.id)
    return true
   end
  end
  return false,'condition_unmet'
 end
 local function aimPoint(w,spec,option)
  local box=C.shoukiWeeklyArt.upper.box
  local x,y=w.primary.x,spec.floorY-spec.artHeight*(box[2]+box[4]-spec.openingPose.chestSourceY)/box[4]
  if option=='left' then return x-170,y end
  if option=='right' then return x+170,y end
  return x,y
 end
 local function aimStep(s,w,spec)
  local q=w.aim
  if not q then return end
  local a,party,m=q.actor,q.party,spec.moves.WN14
  local present=actorParty(s,a)==party
  if not q.slot and party.coopMember then q.slot=party.coopMember.id end
  if not q.fired and (not present or a.hp<=0 or actor(party)~=a or (not q.confirmed and w.clock>=q.started+spec.charge.aimLimit)) then
   releaseAim(w)
   if present then ownEvent(party,w,'WN14:cancel',q.owner) end
   return
  end
  if not q.confirmed then return end
  q.tick=q.tick+1
  if q.tick==m.locks[1] then q.tx,q.ty=aimPoint(w,spec,q.target);ownEvent(party,w,'WN14:lock',q.owner) end
  if q.tick==m.launches[1] then
   local x,y=a.x+a.dir*39,a.y-72
   local dx,dy=q.tx-x,q.ty-y
   local dist=math.max(1,math.sqrt(dx*dx+dy*dy))
   q.fired=true;q.launchX=x;q.launchY=y;w.charge=0;w.shot={x=x,y=y,dx=dx/dist,dy=dy/dist}
   ownEvent(party,w,'WN14:fire',q.owner)
  end
  local shot=w.shot
  if shot then
   local x,y=aimPoint(w,spec,'core')
   for i=1,2 do
    shot.x=shot.x+shot.dx*spec.charge.shotSpeed/2
    shot.y=shot.y+shot.dy*spec.charge.shotSpeed/2
    if math.abs(shot.x-x)<23 and math.abs(shot.y-y)<25 then
     w.shot=nil
     if w.stage=='trial' and w.trialLeft==0 then
      if present then ownEvent(party,w,'WN14:core-hit',q.owner);contribution(party,w,q.owner) end
      posture(s,w,spec,'collapse','WN17');w.trialLeftAt=w.clock;w.trialCasts=0;w.trialFailed=false
      w.trialResult={kind='core-hit'}
      return
     elseif w.stage=='p2' and w.shield>0 then
      w.shield=math.max(0,w.shield-spec.charge.shotDamage)
      if present then ownEvent(party,w,'WN14:guard-hit',q.owner,w.shield);contribution(party,w,q.owner) end
     end
     break
    end
   end
   if w.shot and q.tick>=m.launches[1]+m.ttl then
    w.shot=nil
    if present then ownEvent(party,w,'WN14:miss',q.owner) end
   end
  end
  if q.tick>=m.total then releaseAim(w) end
 end
 function controller.prepare(s,w)
  for _,a in ipairs(s.actors) do w.wasGround[a]=a.ground end
 end
 local function tick(s,w,spec)
  w.clock=w.clock+1;w.stageTick=w.stageTick+1
  if w.stage=='rise' and w.stageTick==180 then C.triggerShake(s,'S2') end
  local name,t,e=w.stage,w.stageTick,w.primary
  aimStep(s,w,spec)
  if name~=w.stage then return end
  if name=='rise' then
   if t>=spec.moves.WN08.total then
    posture(s,w,spec,'p2');w.index=1;w.shield=spec.charge.shield;w.autoAt=w.clock+spec.charge.autoPeriod
    addBlock(s,w,spec,100)
   end
   return
  elseif name=='overload' then
   local on=t>=60 and t<420
   e.invulnerable=not on;e.noAutoTarget=not on
   for _,part in ipairs(w.hands) do part.invulnerable=not on end
   if t>=spec.moves.WN07.total then posture(s,w,spec,'p1') end
   return
  elseif name=='trial' then
   if t==60 then targets(s,w,spec) end
   if t>=spec.trial.deadline then
    posture(s,w,spec,'failure','WN16')
    w.failed={id='WN16',move=spec.moves.WN16,hits={}}
    w.trialResult={kind='timeout',remainingPods=w.trialLeft}
   end
   return
  elseif name=='failure' then
   local card=spec.moves.WN16
   if t==card.windows[1][1] then
    local received=weakKeys()
    damage(s,w,spec,w.failed,1,band(480,540,spec.floorY,480),'electro',received)
    w.trialResult.damage=received
   end
   if t>=card.total then
    posture(s,w,spec,'p2');w.needTrial=false;w.trialLeftAt=w.clock;w.trialCasts=0
    w.trialResult.untilTick=w.clock+120
   end
   return
  elseif name=='collapse' then
   local on=t>=60 and t<spec.moves.WN17.recovery
   e.invulnerable=not on;e.noAutoTarget=not on
   if t>=spec.moves.WN17.total then posture(s,w,spec,'p2');w.needTrial=false;w.trialResult=nil end
   return
  end
  environment(s,w,spec)
  if w.primary.hp<=0 or w.stage~=name then return end
  if name=='p2' then
   if w.shield>0 and w.clock>=w.autoAt then
    w.autoAt=w.clock+spec.charge.autoPeriod;w.shield=w.shield-1
    event(s,w,'WN18:auto',0,w.shield)
   end
   if w.shield==0 and (w.needTrial or w.trialCasts>=spec.trial.retryCasts and
       w.clock>=w.trialLeftAt+spec.trial.retryTicks and w.trialFailed) then
    posture(s,w,spec,'trial','WN15');w.trialLeft=#spec.trial.positions;w.needTrial=false
    w.trialFailed=true;w.trialResult=nil
    return
   end
  end
  if w.cast then runCast(s,w,spec,w.cast);return end
  w.rest=w.rest-1
  if w.rest>0 then return end
  local order=spec.orders[name=='p1' and 1 or 2]
  begin(s,w,spec,order[w.index]);w.index=w.index%#order+1
 end
 function controller.finish(s,w,spec,dt)
  w.remainder=w.remainder+math.min(dt,1/30)*60
  while w.remainder>=1-1e-8 and w.primary.hp>0 do w.remainder=w.remainder-1;tick(s,w,spec) end
  if not s.parties or w.primary.hp<=0 then return end
  for _,a in ipairs(s.actors) do if a.hp>0 then return end end
  cleanupCast(s,w);w.rechallenge=true;w.primary.invulnerable=true
 end
 local function threatRim(b,draw)
  local right=math.min(960,b.hi)
  local left=math.max(0,b.lo)
  local top=math.max(0,b.y-b.h)
  local bottom=math.min(540,b.y+5)
  if left>=right or top>=bottom then return end
  local sw=math.min(3,right-left)
  local sh=math.min(3,bottom-top)
  draw(left,top,right-left,sh,'#f8a9db')
  draw(left,top,sw,bottom-top,'#f8a9db')
  draw(right-sw,top,sw,bottom-top,'#f8a9db')
  draw(left,bottom-sh,right-left,sh,'#f8a9db')
 end
 local function coreTargetRim(x,y,draw)
  local color='#a1ffe3'
  draw(x-23,y-25,46,2,color)
  draw(x-23,y-25,2,50,color)
  draw(x+21,y-25,2,50,color)
  draw(x-23,y+23,46,2,color)
 end
 local function boltRim(p,draw)
  threatRim({lo=p.drawX-p.radius,hi=p.drawX+p.radius,
    y=p.y+p.radius,h=p.radius*2+45},draw)
 end
 local function armWaveRim(b,active,draw)
  local left,right,top,bottom=b.lo,b.hi,b.y-b.h,b.y+5
  local color=active and '#e4a8ff' or '#ad8bce'
  local width=active and 4 or 2
  draw(left,top,right-left,width,color)
  draw(left,top,width,bottom-top,color)
  draw(right-width,top,width,bottom-top,color)
  draw(left,bottom-width,right-left,width,color)
 end
 local function armWaveStart(w,c,i,first)
  if c.id~='WN02' or i==3 then return first end
  local untilTick=w.suppressed[i==1 and 'left' or 'right'] or 0
  return math.max(first,c.t+untilTick-w.clock)
 end
 local function warnings(spec,c,w)
  local out={}
  if not c or c.t>=c.move.recovery then return out end
  for i,win in ipairs(c.move.windows) do
   local start=armWaveStart(w,c,i,win[1])
   if c.t<win[2] and start<win[2] and (c.id~='WN13' or i==1 or c.t>=144) then
    local b=castShape(spec,c,i)
    if b then out[#out+1]={b=b,start=start,element=elementFor(c,i)} end
   end
  end
  return out
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=C.currentWeeklyBoss(s)
  if w and spec.controller=='shouki' then
   for _,hint in ipairs(warnings(spec,w.cast,w)) do
    local b=hint.b
    if hint.start-w.cast.t<=36 and inside(a,b) then
     local l,r=b.lo-19,b.hi+19
     if a.x-l<r-a.x and l>=20 or r>940 then return math.max(20,l) end
     return r
    end
   end
  end
  if avoid then return avoid(s,a) end
 end
 local ease=C.stygianEase
 local function machinePose(w,c,spec)
  local name,t=w.stage,w.stageTick
  local stopped=name=='overload' and spec.moves.WN07 or name=='collapse' and spec.moves.WN17
  if stopped then
   local depth=name=='collapse' and 132 or 94
   local sink=ease(t/47)*(1-ease((t-stopped.recovery)/(stopped.total-stopped.recovery)))
   if sink==0 then return end
   return function(u,v)
    local above=math.min(1,(1-v)*2.1)
    local shoulder=math.abs(u-.5)
    return -88*(u-.5)*above*sink,(depth+56*shoulder)*above*sink
   end
  end
  if not c or c.id~='WN01' and c.id~='WN02' then return end
  local left,right={0,0},{0,0}
  local function pulse(side,age)
   local wind=ease((age+40)/26)*(1-ease((age+14)/17))
   local impact=ease((age+13)/17)*(1-ease((age-4)/24))
   side[1]=side[1]+6*wind+12*impact
   side[2]=side[2]-14*wind+18*impact
  end
  for i,window in ipairs(c.move.windows) do
   local age=c.t-window[1]
   if c.id=='WN01' then pulse(c.dir<0 and left or right,age)
   elseif i==3 then pulse(left,age);pulse(right,age)
   elseif not armSuppressed(w,i) then pulse(i==1 and left or right,age) end
  end
  if left[1]+right[1]==0 then return end
  return function(u,v)
   local side=u<.5 and left or right
   local arm=ease((math.abs(u-.5)-.11)/.26)*math.min(1,(1-v)*3.2)
   return (u<.5 and 1 or -1)*side[1]*arm,side[2]*arm
  end
 end
 -- Full-body key poses from the order-39 sheet (evidence/shouki-weekly-pose-audit.json), drawn from
 -- WN08 t90 on and through P2; P1 and the overload keep the upper body. Every cell faces the viewer;
 -- the second value mirrors the pose (the raised leg of WN09 toward its step, the lean of WN12 toward
 -- its run). The pivot is the chest core's column on the lowest foot tip.
 local fullHold={WN09=true,WN10=true,WN11=true,WN12=true,WN13=true}
 local function fullStep(w,c,spec,t)
  local id=c.id
  if id=='WN09' then
   -- Knee up from t0..42, step [102,114) at target-75 and [192,204) at target+75: the raised leg
   -- (drawn on the right) and the stamping stance turn toward each landing.
   local i=t<150 and 1 or 2
   local b=castShape(spec,c,i)
   local mirror=(b.lo+b.hi)/2<w.primary.x
   if t<42 then return 'full-ready' elseif t<102 then return 'full-lift',mirror elseif t<150 then return 'full-stomp',mirror
   elseif t<192 then return 'full-lift',mirror end
   return 'full-stomp',mirror
  elseif id=='WN10' then
   -- Five orbs gathered at the chest and sent from the rings.
   return t<48 and 'full-ready' or 'full-core'
  elseif id=='WN11' or id=='WN13' then
   -- Arms spread over the three marks / the two sweeping bands.
   return t<60 and 'full-ready' or 'full-spread'
  elseif id=='WN12' then
   -- Whole body leans forward from t0 and runs along c.dir (drawn leaning right).
   return 'full-charge',c.dir<0
  end
  return 'full-ready'
 end
 local function fullPose(w,c,spec)
  local name,t=w.stage,w.stageTick
  if name=='p1' or name=='overload' then return end
  if name=='rise' then
   -- WN08: the upper body draws back until t90, the legs extend and land toe first at t180 (the one
   -- shake), then both palms close the shield ring on the chest.
   if t<90 then return end
   return t<150 and 'full-rise' or t<180 and 'full-lift' or t<204 and 'full-stomp' or 'full-core'
  elseif name=='trial' then return 'full-core'
  elseif name=='failure' then return t<spec.moves.WN16.recovery and 'full-spread' or 'full-ready'
  elseif name=='collapse' then
   -- WN17: the core ring breaks, then the knee and one hand drop; rise from RECOVERY.
   local m=spec.moves.WN17
   return t<24 and 'full-core' or t<m.recovery and 'full-kneel' or 'full-rise'
  end
  if not c then return 'full-ready' end
  -- Hold the last pose for 30 ticks of RECOVERY, then stand ready.
  if fullHold[c.id] and c.t>=c.move.recovery then
   if c.t-c.move.recovery<30 then return fullStep(w,c,spec,c.move.recovery-1) end
   return 'full-ready'
  end
  return fullStep(w,c,spec,c.t)
 end
 controller.fullPose=fullPose
 local function drawGiantArms(frame,s,w,c,spec,profile,shapeFor,suppressed)
  if not c or not c.dir or (c.id~='WN01' and c.id~='WN02') then return end
  local parts=C.shoukiGiantArmSheetArt
  local visible={}
  local function drawArm(side,box,window,index)
   local t=c.t
   local first,last=window[1],window[2]
   -- WN02 reuses the right arm for the closing two-hand strike. Split the
   -- 42-tick gap evenly so one arm is never drawn twice on the same frame.
   local lead=(c.id=='WN02' and index==3 and side>0) and 21 or 38
   local rest=(c.id=='WN02' and index==2) and 21 or 28
   if t<=first-lead or t>=last+rest then return end
   local wind=ease((t-first+lead)/(lead-13))
   local strike=ease((t-first+13)/13)
   local release=ease((t-last)/rest)
   local outside=side<0 and -232 or 1192
   local sideName=side<0 and 'left' or 'right'
   local homeX=480+side*285
   local homeY=spec.floorY-270
   local both=c.id=='WN02' and index==3
   local contactWidth=both and 42 or math.min(156,(box.hi-box.lo)*.94)
   local fistWidth=162+(contactWidth-162)*strike
   local fist=parts[sideName..'Fist']
   local fistHeight=fistWidth*fist.box[4]/fist.box[3]
   local aimX=(box.lo+box.hi)/2+(both and side*21 or 0)
   local peakX=homeX+side*73
   local fistX=outside+(peakX-outside)*wind
   fistX=fistX+(aimX-fistX)*strike
   fistX=fistX+(outside-fistX)*release-s.camera
   local floor=spec.floorY
   local fistY=floor-84-258*wind
   fistY=fistY+(floor-2-fistHeight/2-fistY)*strike
   fistY=fistY-84*release
   local shoulderX=homeX+side*(12*wind-32*strike)*(1-release)-s.camera
   local shoulderY=homeY-32*wind*(1-release)+54*strike*(1-release)
   local elbowX=.53*shoulderX+.47*fistX+side*49
   local elbowY=.53*shoulderY+.47*fistY-27
   local presence=wind*(1-release)
   local firstDraw=#frame.draws+1
   local function plate(name,x,y,width,angle)
    C.drawSocketArt(frame,parts[sideName..name],x,y,math.max(.01,width*presence),1,-angle,'rect',profile)
   end
   local function link(x1,y1,x2,y2,plateName,width,thickness)
    local dx,dy=x2-x1,y2-y1
    local length=math.sqrt(dx*dx+dy*dy)
    if length<1 then return end
    local angle=math.atan(dy,dx)
    -- A narrow inner joint remains connected when the plates spread apart.
    for _,stripe in ipairs({{thickness,'#392e49'},{thickness*.47,'#b88c5f'}}) do
     local h=stripe[1]*presence
     frame.draws[#frame.draws+1]={kind='rect',x=x1+math.sin(angle)*h/2,y=y1-math.cos(angle)*h/2,
      w=length,h=h,rotation=angle,color=stripe[2]}
    end
    plate(plateName,(x1+x2)/2,(y1+y2)/2,math.min(width,length*.92),angle-math.pi/2)
   end
   link(shoulderX,shoulderY,elbowX,elbowY,'Upper',110,43)
   link(elbowX,elbowY,fistX,fistY,'Forearm',128,46)
   plate('Elbow',elbowX,elbowY,70,0)
   plate('Shoulder',shoulderX,shoulderY,129,-side*(.18*wind-.30*strike)*(1-release))
   plate('Fist',fistX,fistY,fistWidth,side*.22*(1-strike))
   visible[#visible+1]={side=side,index=index,x=fistX,y=fistY,width=fistWidth,height=fistHeight,
    shoulderX=shoulderX,shoulderY=shoulderY,firstDraw=firstDraw,lastDraw=#frame.draws}

  end
  for i,window in ipairs(c.move.windows) do
   if c.t>window[1]-38 and c.t<window[2]+28 then
    local box=shapeFor(spec,c,i)
    if c.id=='WN01' then drawArm(c.dir,box,window,i)
    elseif i==3 then drawArm(-1,box,window,i);drawArm(1,box,window,i)
    elseif not suppressed(w,i) then drawArm(i==1 and -1 or 1,box,window,i) end
   end
  end
  return visible
 end

 -- Impact marks data start
 local impactParts={
  fireHit={'00000000000000000000000000230003000000','00000220000000330000000002230322300000','00002220033000323000000032200222000000','00000220021200322300230222200223000000','03300000032220322202222232200200003230','02230000032222022222222332200032002230','00230222122332212322323332222212002300','00000322222233222333333332122213000000','00002212233333322333333332332212223000','00001222233333333333333333332222213000','32211233333322222333322223333332222330','33322222222332220000003222222222222223'},
  fireEnd={'000000000000000000000000000000000000','000000000330000000000000000200000000','000000003333000000000000002200000000','000000002332000000000000033330000000','000000002332300000000000333230000000','000000000333300000000000223000003000','000000000003300000320000300000032300','000000000000000000233000000000033000','003220000322300000320000000300000000','023333300323300000000300003230003300','023332300323330000000220323320032230','032223000223323000002220323223032300','000000000033300000000000003300000000'},
  iceHit={'00000000000000000000000003200000000000','00003300000000230000000033300000003000','00033300230000233000003233203200332000','00032330232000223300002303202200323000','00003200233200223233332332202300300030','33300000230020223222223322200003003333','32330020223323222323233222203222003323','03230022222332222033333223223032003230','00000023322232232333332223233323000000','00032222322233233300033333232222230000','02223233333333222333322233332332322230','03332223333332230000003233322222222230'},
  iceEnd={'000000000000000000000000000000000000','000000000000000000000000003000000000','000000002300000000000000022000000000','000030003030000000000000300300000000','000022033003000000000002003300000000','000032002233000000000002322000000000','000000002233000000000002223000223000','003000003223322000022002200000330000','023200000000033000323003000000000000','032230000000023300032000033200000000','000000003230033300000000333230000223','000000032220000300000003232230003320','000000000000000000000000000000000000'},
  thunderTell={'000000000000000000000000','000030000000000000030000','000020000000000000020000','000033000000000000320000','000002000000000000330000','003003300000000003330300','002303300000000003333000','003332330000000033303030','003330030000000033302200','000320330000000033333300','000033330000000000333000','000003323000000003330000','000033333000300003300000','000002323003200333032230','000232303223022333200200','022302223330003021232220','033330222330003222000000'},
  thunderHit={'000000000000300000000000','000000000002200000000000','003000000002200000000000','002300000002100000000230','002200000001220000003200','003320000032220000033200','003333000022210330333200','002303003022223133230230','023323002222321230003320','003023003223322200103020','222333323223322231233200','220222312230032212232000','011202313200002222223020','000023213200003222332022','002211213300003331211222','022001212002200021122110','012002121002233221200220','011121102223022232221110','121111133130002231221122','012011222220022222112220'},
  thunderEnd={'000000000000000000000000','000003000000000000300000','000003300000000003300000','000003330000000033300000','000000333000000333300000','022230033000000030003230','033003033000000330020320','002222000000000000333230','000222000000000000322300','000000000000030000000000','000000000000330000000000','002300033332033330000000','002002003330033300233300','022332233330032322302220','300320033220022300023330'},
  spark={'000000030000000','000000020000000','000000020000000','000000323003000','000020333032000','000032202323000','023033202330320','002333003033200','000230000032000','000020000020000','000003000300000'},
  arc={'00000000000000003000000','30000002200002222000000','31233222302112320003022','02222302112233313321122','00233220333222023332323','00222222330022032223220','00000000000022233223200'},
 }
 -- Impact marks data end
 local impactInk={
  pyro={'#b94d2c','#ff8d44','#ffe790'},
  cryo={'#2869aa','#58b9ef','#cbf4fc'},
  electro={'#59328a','#ba74ef','#eccaff'},
 }
 local function impactTile(name,colors,x,bottom,span,put)
  local rows=impactParts[name]
  local step=math.max(1,math.floor(span/#rows[1]))
  local left=math.floor(x-step*#rows[1]/2)
  for i,row in ipairs(rows) do
   local col=1
   while col<=#row do
    local ink=row:sub(col,col);local last=col+1
    while last<=#row and row:sub(last,last)==ink do last=last+1 end
    if ink~='0' then put(left+(col-1)*step,bottom-(#rows-i+1)*step,(last-col)*step,step,colors[tonumber(ink)]) end
    col=last
   end
  end
 end
 local function drawImpactMarks(w,c,spec,shape,put)
  if not c or (c.id~='WN01' and c.id~='WN02') then return end
  local thunder=c.id=='WN02'
  for i,win in ipairs(c.move.windows) do
   local start,finish=win[1],win[2]
   if thunder and i<3 then
    local release=w.suppressed[i==1 and 'left' or 'right'] or 0
    start=math.max(start,c.t+release-w.clock)
   end
   if start<finish and c.t>=start-(thunder and 12 or 0) and c.t<finish+12 then
    local box=shape(spec,c,i);local x=(box.lo+box.hi)/2
    local width=math.min(154,box.hi-box.lo-8)
    local age=c.t-finish
    local tail=age>=0
    local scale=tail and (1-math.floor(age/4)*.1) or 1
    local colors=impactInk[c.element]
    local name
    if thunder then
     name=c.t<start and 'thunderTell' or tail and 'thunderEnd' or 'thunderHit'
    else
     name=(c.element=='pyro' and 'fire' or 'ice')..(tail and 'End' or 'Hit')
    end
    local bottom=box.y-6-(tail and math.floor(age/3) or 0)
    impactTile(name,colors,x,bottom,width*scale,put)
    if thunder and c.t>=start and not tail then
     impactTile('arc',colors,x,box.y-5,width,put)
     if i==3 then impactTile('spark',colors,x,bottom-12,width*.48,put) end
    end
   end
  end
 end
 -- Impact marks renderer end
 function controller.observe(f,s,w,spec,mode,profile)
  local b,e,c,name=f.weeklyBoss,w.primary,w.cast,w.stage
  local label={rise='装甲起動',overload='過負荷停止',trial='滅度機と胸部弱点',failure='刹那生滅',collapse='神機崩落'}
  local card={rise='WN08',overload='WN07',trial='WN15',failure='WN16',collapse='WN17'}
  local armored=armorPhase(w)
  b.x,b.y,b.shoukiStage=e.x,e.y,name
  local full,mirror=fullPose(w,c,spec)
  b.fullPose=full
  b.formName=full and '全身・装甲起動後' or armored and '上半身・装甲起動後' or '上半身'
  b.label=c and c.move.title or label[name] or '構え'
  b.move=c and c.id or card[name];b.moveTick=c and c.t or w.stageTick
  b.damageable=e.hp>0 and not e.invulnerable and not (name=='p2' and w.shield>0)
  b.phaseHp={{name='上半身',max=spec.p1Hp,hp=math.max(0,e.hp-spec.p2Hp)},
    {name='装甲起動後',max=spec.p2Hp,hp=math.min(e.hp,spec.p2Hp)}}
  local device=deviceNear(s,w,spec)
  local q=w.aim
  local assist=w.assists[s]
  local state={charge=w.charge,max=spec.charge.max,shield=w.shield,shieldMax=spec.charge.shield,
    p2=armored,blocks={},targets={},canAim=not q and canAim(w,spec) and w.charge==spec.charge.max,
    left=w.clock<(w.suppressed.left or 0),right=w.clock<(w.suppressed.right or 0),
    trialLeft=name=='trial' and w.trialLeft or nil,trialTime=name=='trial' and math.max(0,spec.trial.deadline-w.stageTick) or nil,
    trialSpawning=name=='trial' and w.stageTick<60 or nil,
    assist=assist and assist.index}
  if name=='collapse' and b.damageable then state.exposure=spec.moves.WN17.recovery-w.stageTick end
  if name=='overload' and b.damageable then state.exposure=420-w.stageTick end
  local trial=w.trialResult
  if trial and (not trial.untilTick or w.clock<trial.untilTick) then
   state.trialResult={kind=trial.kind,remainingPods=trial.remainingPods,
    damage=trial.damage and (trial.damage[actor(s)] or 0),resumed=name=='p2'}
  end
  if device then
   state.device={id=device.id,title=device.title,cooldown=math.max(0,(w.deviceCd[device.id] or 0)-w.clock)}
  end
  if q then
   local active=actor(s)
   local mine=q.party==s and q.actor==active
   state.aim={owner=q.owner,slot=q.slot or (q.party.coopMember and q.party.coopMember.id),
    mine=mine,target=q.target,confirmed=not not q.confirmed,fired=not not q.fired,tick=q.tick,
    canConfirm=mine and active.hp>0 and not s.auto and not q.confirmed and canAim(w,spec)}
  end
  b.shouki=state
  if e.hp<=0 then return end
  local function rect(x,y,width,height,color,opacity)
   if width>0 then
    f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=width,h=height,color=color,opacity=opacity}
   end
  end
  local function text(x,y,value,color)
   f.draws[#f.draws+1]={kind='text',x=x-s.camera,y=y,text=value,color=color,size=15}
  end
  local y=spec.floorY
  -- Put the oversized machine behind the party and its combat cues.
  local bodyFrame={draws={},clipToViewport=spec.openingPose.clipToViewport,rectBatches=f.rectBatches}
  local art=C.shoukiWeeklyArt.upper
  local pose=not full and machinePose(w,c,spec)
  if full then
   -- One scale for every full-body pose: the standing pose's chest core (fullCoreLegacy above the
   -- sole) lands on the terminal's aim point, the same point the WN14 shot and core ring use.
   local _,coreY=aimPoint(w,spec,'core')
   art=C.shoukiWeeklyArt[full]
   C.drawFieldDisplayArt(bodyFrame,art,e.x-s.camera,y,art.profiles.legacy.height*(y-coreY)/spec.fullCoreLegacy,
    mode,profile,mirror or false)
  elseif pose then
   C.drawBossPose(bodyFrame,art,e.x-s.camera,y,spec.artHeight,mode,profile,pose,nil,8)
  else
   C.drawFieldDisplayArt(bodyFrame,art,e.x-s.camera,y,spec.artHeight,mode,profile,false)
  end
  b.giantArms=drawGiantArms(bodyFrame,s,w,c,spec,profile,castShape,armSuppressed)
  table.move(f.draws,1,#f.draws,#bodyFrame.draws+1,bodyFrame.draws)
  f.draws=bodyFrame.draws
  for _,p in ipairs(w.floors) do
   local rem=p.expires-w.clock
   local fade=rem<=12 and math.max(.15,rem/12) or 1
   local h=math.max(2,math.floor(10*fade))
   rect(p.x-p.width/2,y-math.floor(h/2),p.width,h,p.element=='pyro' and '#ff9966' or '#99eaff',fade)
   rect(p.x-p.width/2,y-math.max(2,math.floor(7*fade)),p.width,math.max(2,math.floor(6*fade)),colors[p.element],fade)
   if rem>12 then
    for dx=4,p.width-4,13 do rect(p.x-p.width/2+dx,y-11,(p.element=='cryo' and 6 or 4),7,colors[p.element]) end
   end
  end
  drawImpactMarks(w,c,spec,castShape,rect)
  b.warnings={}
  for _,hint in ipairs(warnings(spec,c,w)) do
   local bnd=hint.b
   local on=hint.start<=c.t
   if on and c.id=='WN12' then bnd=band(e.x+c.dir*35,57,y,106) end
   local color=colors[hint.element]
   if c.id=='WN02' then armWaveRim(bnd,on,rect) else
    rect(bnd.lo,bnd.y-bnd.h,bnd.hi-bnd.lo,3,color,on and .9 or .52)
    rect(bnd.lo,bnd.y-bnd.h,3,bnd.h,color,.46)
    rect(bnd.hi-3,bnd.y-bnd.h,3,bnd.h,color,.46)
    rect(bnd.lo,bnd.y-4,bnd.hi-bnd.lo,4,on and color or colors.gold)
   end
   if on and c.id~='WN02' then threatRim(bnd,rect) end
   b.warnings[#b.warnings+1]={lo=bnd.lo,hi=bnd.hi,y=bnd.y,h=bnd.h,starts=hint.start}
  end
  if c and (c.id=='WN03' or c.id=='WN10') then
   for i,launchAt in ipairs(c.move.launches) do
    local left=launchAt-c.t
    local wind=c.id=='WN03'
    local lead=wind and 60 or 18
    if left>0 and left<=lead then
     local high=wind and y-27 or y+c.lanes[i]
     local spread=4+left*.55
     local color=wind and '#a1f6d9' or '#e9c7ff'
     rect(c.origin-spread-2,high-2,5,4,color)
     rect(c.origin+spread-2,high-2,5,4,color)
     rect(c.origin-2,high-spread,4,5,color)
     for step=1,8 do
      local rx=c.origin+c.dir*(step*34)
      if rx>=20 and rx<=940 then rect(rx-5,high-1,10,2,color,.62) end
     end
    end
   end
  end
  if c then for _,p in ipairs(c.shots) do
   boltRim(p,rect)
   rect(p.drawX-p.radius,p.y-4,p.radius*2,8,colors[c.element]);rect(p.drawX-4,p.y-8,8,16,'#f4f1ff')
  end end
  if name=='p1' or name=='overload' then
   if b.damageable then
    for _,x in ipairs({347,480,613}) do
     rect(x-23,y-5,46,4,colors.gold,.64)
     rect(x-3,y-10,6,5,colors.gold)
    end
   end
   for _,d in ipairs(spec.devices) do
    local hot=w.clock>=(w.deviceCd[d.id] or 0)
    local color=hot and (colors[d.id] or colors.electro) or '#818493'
    rect(d.x-20,y-13,40,13,'#423850');rect(d.x-13,y-16,26,5,color)
    rect(d.x-5,y-33,10,17,color);text(d.x,y-38,d.title,color)
   end
   if state.left then rect(347-35,y-92,70,8,colors.electro) end
   if state.right then rect(613-35,y-92,70,8,colors.electro) end
   for _,effect in ipairs({{230,w.windUntil,colors.anemo},{557,w.healUntil,colors.hydro}}) do
    if w.clock<effect[2] then rect(effect[1]-51,y-91,102,91,effect[3],.20) end
   end
  end
  for _,item in ipairs(w.blocks) do
   rect(item.x-11,y-24,22,15,'#4d846b');rect(item.x-7,y-29,14,20,colors.charge)
   text(item.x,y-32,'+'..item.value,colors.charge)
   state.blocks[#state.blocks+1]={x=item.x,y=y,id=item.id,value=item.value}
  end
  for _,part in ipairs(w.targets) do if part.hp>0 then
   rect(part.x-13,y-45,26,45,'#5c4472');rect(part.x-8,y-52,16,37,colors.electro)
   for i=1,part.charges do rect(part.x-23+i*8,y-63,6,6,colors.gold) end
   text(part.x,y-72,tostring(part.index),state.assist==part.index and colors.charge or colors.gold)
   if state.assist==part.index then rect(part.x-26,y-5,52,4,colors.charge) end
   state.targets[#state.targets+1]={x=part.x,y=y,charges=part.charges,index=part.index}
  end end
  if name=='trial' or name=='p2' and w.shield>0 then
   local x,cy=aimPoint(w,spec,'core')
   local exposed=name~='trial' or w.trialLeft==0
   local color=exposed and colors.charge or colors.electro
   state.core={x=x,y=cy,exposed=exposed}
   if exposed then coreTargetRim(x,cy,rect) end
   rect(x-18,cy-19,36,38,color,.22)
   rect(x-19,cy-21,38,4,color);rect(x-19,cy+17,38,4,color)
   rect(x-21,cy-17,4,34,color);rect(x+17,cy-17,4,34,color)
  end
  if q then
   local x,cy=aimPoint(w,spec,q.target)
   if q.tx then x,cy=q.tx,q.ty end
   local ax,ay=q.launchX or q.actor.x,q.launchY or q.actor.y-72
   for i=1,10 do rect(ax+(x-ax)*i/10-2,ay+(cy-ay)*i/10,4,4,colors.charge) end
  end
  if w.shot then rect(w.shot.x-7,w.shot.y-4,14,8,colors.charge) end
  if name=='failure' and w.stageTick==spec.moves.WN16.windows[1][1] then
   threatRim({lo=0,hi=960,y=y,h=480},rect)
  end
  if name=='failure' and w.stageTick<186 then
   local spread=math.floor(math.min(1,w.stageTick/180)*410+30)
   rect(480-spread,y-40,spread*2,5,colors.electro)
   rect(480-spread,y-83,spread*2,42,colors.electro,w.stageTick>=180 and .36 or .13)
  end
 end
 return controller
end
