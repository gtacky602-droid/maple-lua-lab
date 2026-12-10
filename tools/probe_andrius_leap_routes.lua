-- One WA03 cast with ordinary inputs that begin reaction+lag ticks after the first visible landing cue.
return function(C,s,actor,seen,reaction,lag,route)
 local w,spec=C.currentWeeklyBoss(s)
 local begin=seen+reaction+lag
 local dest,ledge
 local hits,keys={},{}
 for t=1,150 do
  local c=w.cast
  local input={}
  if t>begin and route~='idle' and c and c.left then
   local lo,hi=c.left,c.right
   if not dest then
    dest=actor.x
    if actor.x+10>lo and actor.x-10<hi then
     local left,right=math.max(20,lo-14),math.min(940,hi+14)
     dest=math.abs(actor.x-left)<math.abs(actor.x-right) and left or right
    end
    for _,p in ipairs(spec.platforms) do
     if p.y<480 and (not ledge or math.abs(p.x+p.w/2-actor.x)<math.abs(ledge.x+ledge.w/2-actor.x)) then ledge=p end
    end
   end
   if route=='walk' or route=='dodge' then
    input.left=actor.x>dest+2;input.right=actor.x<dest-2
    if route=='dodge' and t==math.max(begin+2,103) and (input.left or input.right) then
     C.action(s,'dodge');keys[#keys+1]={t,'dodge'}
    end
   elseif route=='jump' then
    -- A grounded jump clears the 80 px box from its 9th to its 50th tick.
    local press=math.max(begin+1,90)
    if t>=press and t<120 then input.jump=true end
    if t==press then C.action(s,'jump');keys[#keys+1]={t,'jump'} end
   elseif route=='jumpNow' then
    if t<120 then input.jump=true end
    if t==begin+1 then C.action(s,'jump');keys[#keys+1]={t,'jump'} end
   elseif route=='platform' then
    local x=math.max(ledge.x+24,math.min(ledge.x+ledge.w-24,actor.x))
    local above=actor.ground and actor.y<=ledge.y+3
    if not above then
     input.left=actor.x>x+2;input.right=actor.x<x-2
     -- Hold the key for the full 157 px jump; the ledge is 123.2 px above the floor.
     if actor.x>=ledge.x+12 and actor.x<=ledge.x+ledge.w-12 then
      input.jump=true
      if actor.ground then C.action(s,'jump');keys[#keys+1]={t,'jump'} end
     end
    end
   end
  end
  local before=actor.hp
  C.step(s,1/60,input)
  if actor.hp<before then hits[#hits+1]={t,actor.x,actor.y,before,actor.hp} end
 end
 return hits,keys
end
