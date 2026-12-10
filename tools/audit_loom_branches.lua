-- Run the installed field step and collision routine. Only the independent observation
-- pass skips the decorative art (its danger fills precede those sprites).
return function(C, observer, options)
 local s=C.new(12)
 C.action(s,'story_start')
 C.enterStoryNode(s,'buried-weaving-room')
 C.action(s,'hold_ally_fire')
 local slot,spec=C.currentWeeklyBoss(s)
 assert(slot and spec and spec.controller=='loom')
 local player=s.actors[s.active]
 player.x,player.dir=options.x,options.direction
 local pending,log={},{}
 -- Freeze unsolicited ally attacks so a second actor cannot open the core early.
 -- Both actors retain their actual HP and the boss still damages them normally.
 local resolve=C.resolveCast
 C.resolveCast=function(state,cast,...)
  if cast.id~=s.active then return end
  return resolve(state,cast,...)
 end
 local prior=C.hitFieldArea
 C.hitFieldArea=function(state,source,seen,l,r,t,damage,b,...)
  local before=player.hp
  local ret=prior(state,source,seen,l,r,t,damage,b,...)
  pending[#pending+1]={l,t,r-l,b-t,damage,before,player.hp}
  return ret
 end
 local breaks={}
 local function strike(index)
  local part=slot.shuttles[index]
  -- Isolate source cancellation via the normal damage resolver, without writing HP.
  -- This is a targeted fixture cast, not a claim about approach/input latency.
  local n=0
  while part.hp>0 do
   local prev=part.hp
   C.resolveCast(s,{id=s.active,x=part.x,y=part.y,atk=player.atk,radial=true,
     range=135,limit=1,targetId=part.id,mult=1,dir=1,element='physical',
     gain=0,color='#ffc987',critRate=0})
   assert(part.hp<prev,'fixture strike failed')
   n=n+1
  end
  breaks[#breaks+1]={index,n,s.t}
 end
 local found=false
 local opened=0
 local span=0
 local oldArt=C.drawLoomArt
 local function skipBodyArt() end
 for frame=1,2200 do
  local cast=slot.cast
  local move=cast and cast.move.id
  local tick=cast and cast.tick or 0
  if options.rewired and slot.cycle==0 and move=='LW01' and tick==1 then
   strike(1);strike(2)
  elseif slot.cycle==(options.rewired and 1 or 0) then
   if options.before and frame==spec.noticeTicks then strike(options.before) end
   if move==options.move and options.breakAt==tick+1 and not found then
    strike(options.part)
    if options.both then strike(3-options.part) end
   end
  end
  if options.startY and move==options.move and tick==1 then
   -- Choose the upper platform or floor for the stationary positive control.
   player.y,player.vy,player.ground=options.startY,0,true
  end
  local keys={}
  if move==options.move and (not options.rewired or slot.cycle==1) and options.inputAt and tick+1>=options.inputAt then
   if options.action=='jump' then
    if tick+1==options.inputAt then C.action(s,'jump') end
    keys.jump=true
   else keys[options.action]=true end
  end
  pending={}
  local hp=player.hp
  C.step(s,1/60,keys)
  cast=slot.cast
  if slot.openUntil then opened=opened+1 end
  local inspect=slot.cycle==(options.rewired and 1 or 0) and cast and cast.move.id==options.move
  if inspect or (span>0 and not found) or slot.openUntil then
   local f={weeklyBoss={},draws={}}
   C.drawLoomArt=skipBodyArt
   observer.observe(f,s,slot,spec,'rect','standard')
   C.drawLoomArt=oldArt
   local shown,warning={},{}
   for _,d in ipairs(f.draws) do
    if d.color=='#fa839259' or d.color=='#ec8ba728' then
     local list=d.color=='#fa839259' and shown or warning
     list[#list+1]={d.x,d.y,d.w,d.h}
    end
   end
   -- The packed stage outlines each lane with four edges; only its two vertical
   -- edges carry the warning/live color. Reconstruct a lane only if all four
   -- independently emitted commands agree, including the unshaded interior.
   for i,d in ipairs(f.draws) do
    if (d.color=='#fa8392' or d.color=='#d8819d') and d.w==3 and d.h>10 then
     local right=f.draws[i+1]
     if right and right.color==d.color and right.w==3 and right.y==d.y and right.h==d.h and right.x>d.x then
      local width=right.x+3-d.x
      local top,bottom=false,false
      for j=i+2,#f.draws do
       local line=f.draws[j]
       if line.color=='#efa4cd' and line.x==d.x and line.w==width and line.h==3 then
        top=top or line.y==d.y
        bottom=bottom or line.y==d.y+d.h-3
       end
      end
      assert(top and bottom,'incomplete native warning outline')
      local list=d.color=='#fa8392' and shown or warning
      list[#list+1]={d.x,d.y,width,d.h}
     end
    end
   end
   if inspect or (span>0 and not found) then
    span=span+1
    log[#log+1]={tick=inspect and cast.tick or span,hit=pending,draw=shown,tell=warning,
      x=player.x,y=player.y,hp=player.hp,before=hp,camera=s.camera,stage=f.weeklyBoss.stage}
    if inspect and options.sampleTick==cast.tick then
     local rects={}
     for _,d in ipairs(f.draws) do
      if d.kind=='rect' then rects[#rects+1]={d.x,d.y,d.w,d.h,d.color} end
     end
     log[#log].ink=rects
    end
   end
   if slot.openUntil then assert(#shown==0 and #warning==0 and #pending==0) end
   if span>0 and not inspect then found=true end
  end
  if found and (not options.both or opened>=(options.rewired and 2 or 1)*spec.openTicks) then break end
 end
 C.resolveCast=resolve
 C.hitFieldArea=prior
 assert(found,table.concat({'missing attack',options.move,options.x,slot.cycle,tostring(slot.phase),tostring(s.story.node),tostring(s.auto),tostring(s.holdAllyFire),slot.primary.hp,player.hp},' '))
 return log,breaks,opened
end
