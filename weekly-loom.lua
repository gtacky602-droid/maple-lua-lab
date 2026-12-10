-- The closed body and each shuttle use separate hit targets.
return function(C)
 local loom={}
 local previousAvoid=C.aiAvoidTarget
 local gold,mint,rose='#ffd083','#b4f4d4','#efa4cd'
 local function current(state)
  local slot,spec=C.currentWeeklyBoss(state)
  if spec and spec.controller=='loom' then return slot,spec end
 end
 local function removeTargets(state,slot,keepBody)
  for i=#state.enemies,1,-1 do
   local enemy=state.enemies[i]
   if (not keepBody and enemy==slot.primary) or enemy.loomOwner==slot.primary then
    table.remove(state.enemies,i)
   end
  end
 end
 local function newShuttles(slot,spec)
  slot.shuttles={}
  for i,row in ipairs(spec.shuttles) do
   slot.shuttles[i]={id=row.entity,name=row.name,x=row.x,y=spec.floorY,
       hitTop=spec.floorY-70,hitBottom=spec.floorY,hp=spec.shuttleHP,maxhp=spec.shuttleHP,
       level=spec.level,custom=true,noRewards=true,boss=true,warning=0,weeklyPart=true,
       respawn=math.huge,loomOwner=slot.primary,coopRewardTarget=slot.primary}
  end
 end
 local function installShuttles(state,slot)
  for _,part in ipairs(slot.shuttles) do state.enemies[#state.enemies+1]=part end
 end
 function loom.spawn(_,slot,spec)
  slot.intro=spec.noticeTicks
  slot.cycle=0
  slot.rotationIndex=1
  slot.openUntil=nil
  slot.primary.underground=true
  slot.primary.invulnerable=true
  slot.primary.hitTop=spec.floorY-115
  slot.primary.hitBottom=spec.floorY-43
  -- Previously locked attacks must still consult this on contact.
  slot.primary.acceptsCast=function() return slot.openUntil~=nil end
  newShuttles(slot,spec)
 end
 function loom.attach(state,slot)
  removeTargets(state,slot)
  state.enemies[#state.enemies+1]=slot.primary
  installShuttles(state,slot)
  for _,party in ipairs(state.parties or {state}) do
   party.grappleNodes={}
   party.selectedGrapple=1
   for _,actor in ipairs(party.actors) do actor.grapple=nil end
  end
 end
 function loom.cleanup(state,slot)
  removeTargets(state,slot)
  slot.cast=nil
  slot.openUntil=nil
  slot.shuttles={}
 end
 local function newCast(state,slot,spec,move)
  local actor=C.weeklyTargetActor(state,slot.primary.x) or slot.primary
  local x=math.max(150,math.min(810,actor.x))
  local zones={}
  local function add(left,right,top,bottom,at,sourceIndex)
   if sourceIndex and slot.shuttles[sourceIndex].hp<=0 then return end
   zones[#zones+1]={left=left,right=right,top=top,bottom=bottom,at=at,
         untilTick=at+12,sourceIndex=sourceIndex,seen={}}
  end
  if move.id=='LW01' then
   add(160,415,392,480,64,1)
   add(545,800,392,480,106,2)
  elseif move.id=='LW02' then
   add(x-72,x+72,315,480,70)
  elseif move.id=='LW03' then
   add(90,870,438,480,70)
  elseif move.id=='LW04' then
   add(140,408,331,390,64,1)
   add(552,820,331,390,64,2)
   add(390,570,422,480,126)
  end
  return {move=move,tick=0,zones=zones}
 end
 function loom.prepare(state,slot,spec,_,dt)
  if slot.intro>0 then
   slot.intro=slot.intro-1
   slot.phase='notice'
   return
  end
  slot.phase='combat'
  if slot.openUntil then
   local nextTime=state.t+(state.coopWorld and 0 or dt)
   if nextTime+1e-8<slot.openUntil then return end
   slot.openUntil=nil
   slot.primary.underground=true
   slot.primary.invulnerable=true
   newShuttles(slot,spec)
   installShuttles(state,slot)
   slot.rotationIndex=1
  end
  if not slot.cast then
   local rotation=slot.cycle>0 and spec.rewiredRotation or spec.rotation
   local move=spec.moves[rotation[slot.rotationIndex]]
   slot.rotationIndex=1+slot.rotationIndex%#rotation
   slot.cast=newCast(state,slot,spec,move)
  end
  slot.cast.tick=slot.cast.tick+1
 end
 local function aliveSource(slot,area)
  return not area.sourceIndex or slot.shuttles[area.sourceIndex].hp>0
 end
 function loom.finish(state,slot,spec)
  if slot.phase~='combat' or slot.openUntil then return end
  if slot.shuttles[1].hp<=0 and slot.shuttles[2].hp<=0 then
   slot.cycle=slot.cycle+1
   slot.cast=nil
   removeTargets(state,slot,true)
   slot.primary.underground=false
   slot.primary.invulnerable=false
   slot.openUntil=state.t+spec.openTicks/60
   for _,party in ipairs(state.parties or {state}) do
    C.combatEvent(party,'loom_exposed',0,slot.primary.id,slot.cycle)
   end
   return
  end
  local cast=slot.cast
  if not cast then return end
  for _,area in ipairs(cast.zones) do
   if aliveSource(slot,area) and cast.tick>=area.at and cast.tick<area.untilTick then
    C.hitFieldArea(state,slot.primary,area.seen,area.left,area.right,area.top,cast.move.damage,area.bottom,nil,cast.move.id)
   end
  end
  if cast.tick>=cast.move.total then slot.cast=nil end
  if not state.parties then return end
  for _,actor in ipairs(state.actors) do if actor.hp>0 then return end end
  slot.cast=nil;slot.rechallenge=true
 end
 function C.aiAvoidTarget(state,actor)
  local slot=current(state)
  if slot and slot.cast then
   local cast=slot.cast
   for _,area in ipairs(cast.zones) do
    if aliveSource(slot,area) and area.at-46<=cast.tick and cast.tick<area.untilTick
        and actor.x>=area.left-12 and actor.x<=area.right+12
        and actor.y>area.top and actor.y-50<area.bottom then
     if area.right-area.left>650 and actor.ground then
      if cast.tick>=area.at-15 then actor.buffer=.1 end
      return actor.x
     end
     local left,right=area.left-22,area.right+22
     if right>930 or (left>=30 and actor.x-left<right-actor.x) then return math.max(24,left) end
     return math.min(936,right)
    end
   end
  end
  return previousAvoid and previousAvoid(state,actor)
 end
 local function rect(draws,x,y,w,h,color)
  draws[#draws+1]={kind='rect',x=x,y=y,w=w,h=h,color=color}
 end
 local function label(draws,x,y,text,color,size)
  draws[#draws+1]={kind='text',x=x,y=y,text=text,color=color,size=size or 12}
 end
 local function spoolWrap(draws,x,y,i)
  local base=i==1 and '#c5b9a4' or '#9e323d'
  local fiber=i==1 and '#fff0d7' or '#ea5960'
  rect(draws,x-13,y-53,26,15,base)
  for row=0,3 do rect(draws,x-12+row%2,y-52+row*3,24-row%2,2,fiber) end
 end
 local function threadCue(draws,move,area,tick)
  local red,white='#dc424b','#f4e7ce'
  local left,right=area.left+6,area.right-6
  local width=right-left
  local y=math.floor((area.top+area.bottom)/2)
  local source=area.sourceIndex
  local live=tick>=area.at
  local fade=live and tick>=area.untilTick-3
  if not source and move=='LW02' then
   local cx=math.floor((area.left+area.right)/2)
   local top,bottom=area.top+4,area.bottom-4
   local height=math.max(8,bottom-top)
   if live and not fade then
    rect(draws,cx-4,top,3,height,white)
    rect(draws,cx+1,top,3,height,red)
   else
    local count=math.max(4,math.floor(height/20))
    for n=0,count-1 do
     local py=top+n*height/count
     rect(draws,cx-4,py,3,fade and 5 or 9,white)
     rect(draws,cx+1,py+2,3,fade and 4 or 7,red)
    end
   end
   return
  end
  if not source and move~='LW03' and move~='LW04' then return end
  local crossing=not source and move=='LW04'
  local paired=source==2 or move=='LW03'
  local ink=paired and red or white
  local function stitch(x,py,w,color)
   rect(draws,x,py,w,3,color)
  end
  if not crossing then
   if live and not fade then
    stitch(left,y,width,ink)
    if paired then stitch(left,y+5,width,ink) end
   else
    local count=math.max(4,math.floor(width/26))
    for n=0,count-1 do
     local x=left+n*width/count
     stitch(x,y,fade and 5 or 9,ink)
     if paired then stitch(x+2,y+5,fade and 3 or 6,ink) end
    end
   end
   return
  end
  -- The two threads meet only inside the central return stitch.
  local center=(left+right)/2
  local slack=live and 2 or 4+4*math.min(1,(area.at-tick)/60)
  for n=0,7 do
   local x=left+n*width/8
   local gap=math.floor(math.abs(n-3.5)*slack/3.5)
   local length=live and not fade and width/8 or (fade and 5 or 9)
   stitch(x,y+(n<4 and -gap or gap),length,white)
   stitch(x,y+(n<4 and gap or -gap)+3,length,red)
  end
  rect(draws,center-5,y-3,10,9,'#8c303b')
  rect(draws,center-3,y-2,4,7,white)
  rect(draws,center+1,y,3,5,red)
 end


 local ease=C.stygianEase
 local function bodyShape(info,spec,now,drive)
  local open=info.stage=='open'
  local rising=open and 1-ease((spec.openTicks-info.openTicks)/18) or 0
  local working=math.sin(now*(open and 11 or 6))
  return function(u,v)
   local top=(1-v)^2
   return (2*u-1)*top*(working*(open and 2 or 1)+4*drive-5*rising),
          top*(working*(open and 3 or 1)+8*drive+19*rising)
  end
 end
 function loom.observe(frame,state,slot,spec,mode,profile)
  local info=frame.weeklyBoss
  info.cycle=slot.cycle
  local now=state.coop and C.sharesCoopField(state) and state.coop.time or state.t
  info.openTicks=slot.openUntil and math.max(0,math.ceil((slot.openUntil-now)*60-1e-7)) or 0
  info.stage=slot.openUntil and 'open' or 'sealed'
  info.shuttles={}
  info.zones={}
  if slot.waitUntil then info.label='織機は停止中';return end
  local cast=slot.cast
  info.move=cast and cast.move.id
  info.tick=cast and cast.tick
  info.label=slot.openUntil and '芯が露出' or cast and cast.move.name or '左右の杼を壊す'

  local threadLayer={}
  local draws,old={},frame.draws
  local portalPrefix=#(frame.storyPortals or {})*4
  for i=1,portalPrefix do draws[#draws+1]=old[i] end
  local shuttleDrive={0,0}
  local bodyDrive=0
  if cast then
   for _,area in ipairs(cast.zones) do
    if aliveSource(slot,area) then
     local age=cast.tick-area.at
     local drive=age<0 and -.65*ease(1+age/28) or 1-ease(age/20)
     if area.sourceIndex then shuttleDrive[area.sourceIndex]=drive
     else bodyDrive=drive end
    end
    if aliveSource(slot,area) and area.at-60<=cast.tick and cast.tick<area.untilTick then
     local active=cast.tick>=area.at
     rect(draws,area.left,area.top,area.right-area.left,area.bottom-area.top,active and '#fa839259' or '#ec8ba728')
     rect(draws,area.left,area.top,area.right-area.left,2,rose)
     rect(draws,area.left,area.bottom-3,area.right-area.left,3,rose)
     threadCue(threadLayer,cast.move.id,area,cast.tick)
     info.zones[#info.zones+1]={left=area.left,right=area.right,top=area.top,bottom=area.bottom,
                              active=active,at=area.at}
    end
   end
  end
  local layer={draws=draws}
  local body=slot.primary
  local working=slot.phase=='combat'
  C.drawLoomArt(layer,body.x,body.y,slot.openUntil and 'open' or 'closed',mode,profile,
              working and bodyShape(info,spec,now,bodyDrive))
  for i,part in ipairs(slot.shuttles) do
   local broken=part.hp<=0
   local drive=working and not broken and shuttleDrive[i] or 0
   local towardBody=i==1 and 1 or -1
   C.drawLoomArt(layer,part.x+24*towardBody*drive,part.y-6*math.abs(drive),
               broken and 'broken' or 'shuttle',mode,profile)
   if not broken then spoolWrap(draws,part.x+24*towardBody*drive,part.y-6*math.abs(drive),i) end
   info.shuttles[i]={id=part.id,name=part.name,broken=broken,hp=part.hp,maxhp=part.maxhp,x=part.x,y=part.y}
   label(draws,part.x,part.y-84,part.name,broken and '#c3b2c4' or gold)
  end
  for _,d in ipairs(threadLayer) do draws[#draws+1]=d end
  for i=portalPrefix+1,#old do draws[#draws+1]=old[i] end
  if slot.openUntil then
   label(draws,480,65,string.format('芯が露出  %.1f秒',info.openTicks/60),mint,14)
  else
   label(draws,480,65,'左右の杼を壊すと芯が開く',gold,14)
  end
  frame.draws=draws
 end
 return loom
end
