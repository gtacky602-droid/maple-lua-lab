return function(C)
 local combat={packRectArt=true}
 local pulseColor='#9beef4'
 local ordinaryWarningColor='#eebf81'
 local counterColor='#a1f5e0'
 local echoColor='#eff0ad'
 local returnColor='#b4fbce'
 local mitigate=C.mitigateDamage

 function C.mitigateDamage(s,a,damage,source,blockable,telegraphed)
  local counter=source and source.swimCounter
  if counter and s.storySwimming and s.t<(a.swimGuardUntil or 0) then
   a.swimGuardUntil=nil
   a.swimCounterUntil=s.t+counter.chargeSeconds
   s.effects[#s.effects+1]={x=a.x,y=a.y-26,w=54,h=68,life=.32,color=counterColor}
   C.combatEvent(s,'swim_guard_catch',a.id,source.id,damage)
   return 0
  end
  return mitigate(s,a,damage,source,blockable,telegraphed)
 end

 local function clamp(value,lo,hi)
  return math.max(lo,math.min(hi,value))
 end

 local function setDepth(boss,spec,y)
  boss.y=y
  boss.hitTop=y-spec.bodyHalfHeight
  boss.hitBottom=y+spec.bodyHalfHeight
 end

 local function guarded(boss)
  return boss.waterGuard==true
 end

 local function setupBody(body,spec)
  body.element=spec.element
  body.hitHalfWidth=spec.bodyHalfWidth
  body.drawHeight=spec.bodyHalfHeight
  body.waterPose='idle'
  setDepth(body,spec,body.y)
 end

 function combat.spawn(boss,spec)
  boss.memberName=spec.memberName
  setupBody(boss,spec)
  local p=spec.partner
  if not p then return end
  local home=boss.home+p.offsetX
  local partner=C.bindFieldPartner(boss,{
   id=p.entity,fieldBoss=boss.fieldBoss,boss=true,custom=true,x=home,home=home,
   y=boss.y+p.offsetY,level=boss.level,maxhp=spec.hp,facing=-1,
   respawn=math.huge,warning=0,memberName=p.memberName,
  })
  setupBody(partner,spec)
 end

 function combat.distance(actor,boss)
  local dx,dy=actor.x-boss.x,actor.y-25-boss.y
  return math.sqrt(dx*dx+dy*dy)
 end

 function combat.pursue(boss,spec,target,speed)
  local partner=boss.fieldPartner
  local closest=partner and combat.distance(target,partner)<combat.distance(target,boss) and partner or boss
  local dx,dy=target.x-closest.x,target.y-25-closest.y
  local span=math.sqrt(dx*dx+dy*dy)
  local offsetX,offsetY=0,0
  if partner then offsetX,offsetY=spec.partner.offsetX,spec.partner.offsetY end
  if span>0 then
   boss.x=clamp(boss.x+dx*speed/span,spec.arenaMin+63-math.min(0,offsetX),spec.arenaMax-63-math.max(0,offsetX))
   local minDepth,maxDepth=spec.depthMin-math.min(0,offsetY),spec.depthMax-math.max(0,offsetY)
   setDepth(boss,spec,clamp(boss.y+dy*speed/span,minDepth,maxDepth))
   if partner then
    partner.x=boss.x+offsetX
    setDepth(partner,spec,boss.y+offsetY)
   end
  end
  if target.x~=boss.x then boss.facing=target.x>boss.x and 1 or -1 end
  if partner and target.x~=partner.x then partner.facing=target.x>partner.x and 1 or -1 end
 end

 function combat.begin(boss,spec,move,target)
  boss.waterGuard=move.guardUntil~=nil
  local strikes={}
  local lastActive=0
  for i,stage in ipairs(move.steps) do
   local owner=stage.partner and assert(boss.fieldPartner) or boss
   owner.facing=target.x<owner.x and -1 or 1
   owner.waterPose='brace'
   local x=stage.travel and owner.x or target.x+(stage.offsetX or 0)
   local y=(stage.fromBossDepth and owner.y or target.y-25)+(stage.offsetY or 0)
   if stage.setAt then
    x=clamp(x,spec.arenaMin+stage.halfWidth,spec.arenaMax-stage.halfWidth)
    y=clamp(y,spec.depthMin,spec.depthMax)
   end
   local margin=stage.dash and 65 or 22
   local to=stage.travel and clamp(x+owner.facing*stage.travel,spec.arenaMin+margin,spec.arenaMax-margin) or x
   lastActive=math.max(lastActive,stage.after)
   strikes[i]={
    owner=owner,first=stage.first,after=stage.after,damage=stage.damage,catchable=stage.catchable,orb=stage.orb,
    reflectable=stage.reflectable,dash=stage.dash,y=y,setAt=stage.setAt,
    source={id=owner.id,owner=owner,y=owner.y,damageElement=stage.element or owner.element,
     swimCounter=stage.catchable and spec.swimPlayer.counter or nil},
    origin=x,destination=to,x=x,radius=stage.halfWidth,
    left=math.max(spec.arenaMin,math.min(x,to)-stage.halfWidth),
    right=math.min(spec.arenaMax,math.max(x,to)+stage.halfWidth),
    top=y-stage.halfHeight,bottom=y+stage.halfHeight,seen={},
   }
  end
  local simultaneous=#strikes==2 and strikes[1].first==strikes[2].first
  return {move=move,tick=0,strikes=strikes,lastActive=lastActive,simultaneous=simultaneous}
 end

 function combat.cancel(boss)
  boss.underground=nil
  boss.waterGuard=false
  boss.waterPose='idle'
  if boss.fieldPartner then boss.fieldPartner.waterPose='idle' end
 end

 function combat.shareCast(cast,actors)
  local hitSets={}
  for _,strike in ipairs(cast.strikes) do hitSets[#hitSets+1]=strike.seen end
  C.shareFieldHits(hitSets,actors)
 end

 function combat.tick(s,boss,spec,cast)
  local tick=cast.tick+1
  cast.tick=tick
  if cast.revealedUntil then
   if tick>=cast.revealedUntil then combat.cancel(boss);return true end
   return
  end
  local veil=cast.move.veil
  boss.underground=veil and tick>=veil.first and tick<veil.after or nil
  boss.waterGuard=cast.move.guardUntil and tick<cast.move.guardUntil or false
  boss.waterPose='idle'
  if boss.fieldPartner then boss.fieldPartner.waterPose='idle' end
  for _,strike in ipairs(cast.strikes) do
   local owner=strike.owner
   if strike.reflection then
    local p=strike.reflection
    if not p.impact then
     local progress=clamp((tick-p.at)/(p.arrives-p.at),0,1)
     strike.x=p.x+(boss.x-p.x)*progress
     strike.y=p.y+(boss.y-p.y)*progress
     if progress>=1 then
      p.impact=true
      p.cast.x,p.cast.y=boss.x,boss.y
      C.resolveFieldBacklash(s,boss,p)
      if boss.hp<=0 then return true end
     end
    end
   elseif tick<strike.first and owner.waterPose=='idle' then
    owner.waterPose='brace'
   elseif tick>=strike.first and tick<strike.after then
    owner.waterPose='strike'
    local prior=strike.x
    strike.x=strike.origin+(strike.destination-strike.origin)*(tick-strike.first+1)/(strike.after-strike.first)
    if strike.dash then owner.x=strike.x end
    strike.activeLeft=math.max(strike.left,math.min(prior,strike.x)-strike.radius)
    strike.activeRight=math.min(strike.right,math.max(prior,strike.x)+strike.radius)
    C.hitFieldArea(s,strike.source,strike.seen,strike.activeLeft,strike.activeRight,strike.top,strike.damage,strike.bottom)
   end
  end
  if tick>=math.max(cast.move.total,cast.lastActive) then combat.cancel(boss);return true end
 end

 function combat.damageFactor(s,cast,boss,spec)
  if cast.key~='swimCounter' and guarded(boss) and (cast.x-boss.x)*boss.facing>=0 then return spec.frontGuardFactor end
  return 1
 end

 function combat.label(boss,cast,spec)
  if cast and cast.revealedUntil then return '姿を現した・Jで反撃' end
  if boss.underground then return '潜伏中・波紋の方向へK' end
  if guarded(boss) then return '装甲を閉じた・背後へ' end
  if cast and cast.tick>=cast.lastActive then
   if spec.swimPlayer.sonar or spec.swimPlayer.reflect or spec.dashArena then return '動きが止まった・反撃' end
   return boss.fieldPartner and '二体が減速・反撃' or '装甲が開いた・反撃'
  end
 end

 local function canReturn(strike,tick)
  if not strike.reflectable or strike.reflection then return false end
  if strike.setAt then return tick>=strike.setAt and tick<strike.first end
  return tick>=strike.first and tick<strike.after
 end

 local function aimHint(actor,x,y,skill,offset,behind)
  local dy=y-(actor.y-offset)
  local forward=(x-actor.x)*actor.dir
  if math.abs(dy)>skill.vertical then return dy<0 and 'up' or 'down' end
  if forward<behind then return x<actor.x and 'faceLeft' or 'faceRight' end
  if forward>skill.range then return 'closer' end
 end

 local function returnTarget(actor,cast,skill)
  if not cast then return end
  local candidate,distance,nearest,nearestDistance
  for _,strike in ipairs(cast.strikes) do
   if canReturn(strike,cast.tick) then
    local dx,dy=(strike.x-actor.x)*actor.dir,math.abs(strike.y-(actor.y-28))
    if not aimHint(actor,strike.x,strike.y,skill,28,-12) and (not distance or dx+dy<distance) then
     candidate,distance=strike,dx+dy
    end
    local span=math.abs(dx)+dy
    if not nearestDistance or span<nearestDistance then nearest,nearestDistance=strike,span end
   end
  end
  return candidate,nearest
 end

 function combat.swimAction(s,boss,spec,key,cast)
  local a=s.actors[s.active]
  if a.hp<=0 then return end
  local skill=spec.swimPlayer
  if key=='normal' then
   if boss.hp<=0 or (a.cd.swimPulse or 0)>0 then return end
   a.cd.swimPulse=skill.pulseCooldown
   local counter=skill.counter and s.t<(a.swimCounterUntil or 0) and skill.counter
   local range=counter and counter.range or skill.range
   local color=counter and counterColor or pulseColor
   local x,y=a.x+a.dir*24,a.y-28
   if counter then
    a.swimCounterUntil=nil
    C.combatEvent(s,'swim_counter',a.id,boss.id)
   end
   s.effects[#s.effects+1]={x=x+a.dir*range*.46,y=y,w=range*.92,h=counter and 32 or 22,life=.23,color=color}
   local targetId
   if not boss.fieldPartner then targetId=boss.id end
   C.resolveCast(s,{id=a.id,targetId=targetId,key=counter and 'swimCounter' or 'swimPulse',x=x,y=y,dir=a.dir,
    range=range,vertical=skill.vertical,limit=1,mult=skill.multiplier*(counter and counter.power or 1),color=color,
    element='physical',atk=a.atk,gain=0,isNormal=true})
  elseif key=='skill1' and skill.reflect and boss.hp>0 and (a.cd.swimReflect or 0)<=0 then
   local reflection=skill.reflect
   a.cd.swimReflect=reflection.cooldown
   local target=returnTarget(a,cast,reflection)
   if target then
    local arrives=cast.tick+reflection.returnTicks
    local hit={id=a.id,targetId=boss.id,key='swimBubbleReturn',x=boss.x,y=boss.y,
     radial=true,range=12,vertical=24,limit=1,mult=1,atk=reflection.power,
     color=returnColor,element='physical',gain=0}
    target.reflection={at=cast.tick,arrives=arrives,x=target.x,y=target.y,party=s,cast=hit,
     damage=C.enemyHitDamage(s,hit,boss,hit.mult,hit.element),impactKind='swim_bubble_impact'}
    cast.lastActive=math.max(cast.lastActive,arrives)
    C.combatEvent(s,'swim_bubble_return',a.id,boss.id)
   else
    s.effects[#s.effects+1]={x=a.x+a.dir*reflection.range/2,y=a.y-28,w=reflection.range,
     h=reflection.vertical*2,life=.18,color=returnColor}
   end
  elseif key=='skill1' and skill.sonar and boss.hp>0 and (a.cd.swimSonar or 0)<=0 then
   local sonar=skill.sonar
   a.cd.swimSonar=sonar.cooldown
   local y=a.y-27
   s.effects[#s.effects+1]={x=a.x+a.dir*sonar.range/2,y=y,w=sonar.range,h=sonar.vertical*2,life=.28,color=echoColor}
   if boss.underground and cast and not aimHint(a,boss.x,boss.y,sonar,27,0) then
    boss.underground=nil
    boss.waterPose='idle'
    cast.revealedUntil=cast.tick+sonar.exposureTicks
    C.combatEvent(s,'swim_sonar_reveal',a.id,boss.id)
   else
    C.combatEvent(s,'swim_sonar_miss',a.id,boss.id)
   end
  elseif key=='skill1' and skill.counter and boss.hp>0 and (a.cd.swimGuard or 0)<=0 then
   a.swimGuardUntil=s.t+skill.counter.guardSeconds
   a.cd.swimGuard=skill.counter.cooldown
   C.combatEvent(s,'swim_guard_begin',a.id,boss.id)
  elseif (key=='jump' or key=='dodge') and (a.cd.swimBurst or 0)<=0 then
   local dx,dy=a.swimDx or 0,a.swimDy or 0
   if dx==0 and dy==0 then dx=a.dir end
   local distance=skill.burstDistance/math.sqrt(dx*dx+dy*dy)
   a.x=clamp(a.x+dx*distance,20,s.worldwidth-20)
   a.y=clamp(a.y+dy*distance,s.storySwimming.top,s.storySwimming.bottom)
   a.inv=math.max(a.inv,skill.burstInvulnerability)
   a.cd.swimBurst=skill.burstCooldown
   s.camera=clamp(a.x-400,0,math.max(0,s.worldwidth-960))
   C.combatEvent(s,'swim_burst',a.id)
  end
 end

 function combat.swimStep(s,boss,spec,input)
  local a=s.actors[s.active]
  a.swimDx=(input.right and 1 or 0)-(input.left and 1 or 0)
  a.swimDy=(input.down and 1 or 0)-(input.up and 1 or 0)
  if input.attack then combat.swimAction(s,boss,spec,'normal') end
 end

 function combat.swimStatus(s,boss,spec,cast)
  local a=s.actors[s.active]
  local status={pulseCooldown=a.cd.swimPulse or 0,burstCooldown=a.cd.swimBurst or 0,guard=guarded(boss)}
  if spec.swimPlayer.counter then
   status.counter={cooldown=a.cd.swimGuard or 0,guarding=s.t<(a.swimGuardUntil or 0),ready=s.t<(a.swimCounterUntil or 0)}
  end
  if spec.swimPlayer.reflect then
   local reflect=spec.swimPlayer.reflect
   local target,nearest
   if boss.hp>0 then target,nearest=returnTarget(a,cast,reflect) end
   local orb=target or nearest
   status.reflect={cooldown=a.cd.swimReflect or 0,ready=target~=nil}
   if orb then
    status.reflect.remaining=(orb.setAt and orb.first or orb.after)-cast.tick
    status.reflect.hint=not target and aimHint(a,orb.x,orb.y,reflect,28,-12) or nil
   end
  end
  if spec.swimPlayer.sonar then
   local hidden=boss.hp>0 and boss.underground==true
   local hint=hidden and aimHint(a,boss.x,boss.y,spec.swimPlayer.sonar,27,0) or nil
   status.sonar={cooldown=a.cd.swimSonar or 0,hidden=hidden,ready=hidden and not hint,hint=hint,
    exposed=cast and cast.revealedUntil and (cast.revealedUntil-cast.tick)/60 or 0}
  end
  return status
 end

 function combat.frame(field,boss,spec,cast)
  field.warnings={}
  if not cast or cast.revealedUntil then return end
  for _,strike in ipairs(cast.strikes) do
   local reflection=strike.reflection
   if reflection and not reflection.impact then
    field.warnings[#field.warnings+1]={orb={x=strike.x,y=strike.y},returning=true}
   elseif not reflection and cast.tick<strike.after then
    field.warnings[#field.warnings+1]={
     left=strike.left,right=strike.right,top=strike.top,bottom=strike.bottom,
     first=strike.first,after=strike.after,active=cast.tick>=strike.first,catchable=strike.catchable or nil,
     activeLeft=strike.activeLeft,activeRight=strike.activeRight,sourceId=spec.partner and strike.owner.id or nil,
     orb=strike.orb and {x=strike.x,y=strike.y} or nil,reflectable=strike.reflectable or nil,dash=strike.dash or nil,
     setAt=strike.setAt,returnWindow=canReturn(strike,cast.tick) or nil,
    }
   end
  end
 end

 local function band(f,x,y,w,h,color)
  f.draws[#f.draws+1]={kind='rect',x=x,y=y,w=w,h=h,color=color}
 end

 function combat.draw(f,s,boss,spec,cast,mode,profile)
  if cast and not cast.revealedUntil then
   for i,strike in ipairs(cast.strikes) do
    local reflection=strike.reflection
    if reflection and not reflection.impact then
     f.draws[#f.draws+1]={kind='effect',x=strike.x-s.camera,y=strike.y,
      w=strike.radius*2,h=strike.bottom-strike.top,alpha=1,color=returnColor}
    elseif not reflection and cast.tick<strike.after then
     local left,right=strike.left-s.camera,strike.right-s.camera
     local top,bottom=strike.top,strike.bottom
     local ready=canReturn(strike,cast.tick)
     local preparing=strike.reflectable and cast.tick<strike.first
     local warningColor=(ready or preparing) and returnColor or strike.catchable and counterColor or ordinaryWarningColor
     if strike.orb and (strike.setAt and ready or not strike.setAt and cast.tick>=strike.first) then
      f.draws[#f.draws+1]={kind='effect',x=strike.x-s.camera,y=strike.y,
       w=strike.radius*2,h=bottom-top,alpha=1,color=warningColor}
      if ready then
       f.draws[#f.draws+1]={kind='text',x=strike.x-s.camera,y=strike.y+5,text='K',size=15,color=returnColor}
      end
     else
      band(f,left,top,right-left,bottom-top,warningColor..'23')
      if cast.tick>=strike.first then
       band(f,strike.activeLeft-s.camera,top,strike.activeRight-strike.activeLeft,bottom-top,warningColor..'70')
      end
      band(f,left,top,right-left,2,warningColor)
      band(f,left,bottom-2,right-left,2,warningColor)
      band(f,left,top,2,bottom-top,warningColor)
      band(f,right-2,top,2,bottom-top,warningColor)
     end
     if #cast.strikes>1 then
      local labelX=strike.setAt and strike.x-s.camera or left+15
      local labelY=strike.setAt and top-7 or top+17
      f.draws[#f.draws+1]={kind='text',text=cast.simultaneous and '同時' or tostring(i),
       x=labelX,y=labelY,size=14,color=warningColor}
     end
    end
   end
  end
  if spec.swimPlayer.counter then
   local a=s.actors[s.active]
   if s.t<(a.swimGuardUntil or 0) then
    f.draws[#f.draws+1]={kind='effect',x=a.x-s.camera,y=a.y-27,w=54,h=67,alpha=.8,color=counterColor}
   end
  end
  local function drawBody(body,style)
   local x=body.x-s.camera
   if x<-180 or x>1140 then return end
   local art=C.branchLegendArt[style.art][body.waterPose]
   local offset=style.artPivotOffsets and style.artPivotOffsets[body.waterPose] or style.artPivotOffset
   C.drawFieldDisplayArt(f,art,x,body.y+offset*style.artScale,
    art.box[4]*style.artScale,mode,profile,body.facing>0)
   if body.memberName then
    f.draws[#f.draws+1]={kind='text',text=body.memberName,x=x-32,y=body.y-spec.bodyHalfHeight-19,size=13,color='#e6f6ff'}
   end
  end
  if boss.underground and cast and cast.move.veil then
   local trace=(cast.tick-cast.move.veil.first)%38
   if trace<24 then
    f.draws[#f.draws+1]={kind='effect',x=boss.x-s.camera,y=boss.y,
     w=24+trace*1.8,h=18+trace,alpha=.96-trace*.025,color=echoColor}
   end
  else
   drawBody(boss,spec)
  end
  if boss.fieldPartner then drawBody(boss.fieldPartner,spec.partner) end
 end

 return combat
end
