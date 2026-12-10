-- Each run begins before the cast locks. Only ordinary player inputs change the route.
return function(C,castTemplate,spawnNode,id,exp)
 local inputs={{},{left=true},{right=true}}
 return function(startX,firstInput,dir,kind,jumpDelay)
  local s=C.new(12)
  C.action(s,'story_start');C.grantExp(s,exp,'quest')
  C.enterStoryNode(s,'mond-town');C.action(s,'story_accept:dvalin-weekly-commission')
  C.enterStoryNode(s,spawnNode)
  local w=s.weeklySlots[id]
  w.phase='combat'
  w.cast={move=castTemplate,tick=0,dir=1,seen={{},{},{}},counts={},bolts={}}
  s.actors[2].hp=0
  local a=s.actors[1];a.x,a.y,a.ground,a.inv=startX,480,true,0
  local before=a.hp
  local firstLoss,lowest,zone=0,before,0
  local dashAt=nil
  local intersections=0
  local dest=startX
  for i,p in ipairs(s.platforms) do
   if not p.weeklyStep and startX>=p.x and startX<=p.x+p.w then
    local other=s.platforms[i+dir]
    dest=other and other.x+other.w/2 or p.x+p.w/2+dir*107
    break
   end
  end
  for t=1,323 do
   local k=inputs[1]
   if kind~='hold' and t>=firstInput then
    if kind=='cross' then
     -- Wait until the visible sweep is close, then pass through it into cleared ground.
     local c=w.cast
     local beam=c.beamX
     if not dashAt and beam and math.abs(a.x-beam)<=jumpDelay then dashAt=t+1 end
     if dashAt==t+1 then k=inputs[dir<0 and 2 or 3] end
     if t==dashAt then C.action(s,'dodge') end
    else
     if (dest-a.x)*dir>4 then k=inputs[dir<0 and 2 or 3] end
     if kind=='dash' or kind=='both' then
      if t==firstInput+1 then C.action(s,'dodge') end
     end
     if kind=='jump' or kind=='both' then
      if t==firstInput+jumpDelay then C.action(s,'jump') end
      if t>=firstInput+jumpDelay and t<firstInput+jumpDelay+8 then
       k={left=k.left,right=k.right,jump=true}
      end
     end
   end
   end
   C.step(s,1/60,k)
   if a.hp<lowest then lowest=a.hp;if firstLoss==0 then firstLoss=t end end
   if t>=90 and t<234 then
    local x=w.cast.beamX
    if a.x+10>x-38 and a.x-10<x+38 and a.y>390 and a.y-50<480 then
     intersections=intersections+1
    end
   end
   if t==90 then zone=w.cast.zone end
  end
  return before,lowest,firstLoss,a.x,zone,intersections
 end
end
