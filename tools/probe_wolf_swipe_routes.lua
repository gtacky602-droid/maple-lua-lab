return function(C,s,actor,lo,hi,seen,reaction,lag,route)
 local begin=seen+reaction+lag
 local left,right=math.max(20,lo-14),math.min(940,hi+14)
 local dest=actor.x
 if actor.x+10>lo and actor.x-10<hi then
  if left+10>lo then dest=right
  elseif right-10<hi then dest=left
  else dest=math.abs(actor.x-left)<math.abs(actor.x-right) and left or right end
 end
 local hits={}
 for t=1,72 do
  local input={}
  if t>begin and route~='idle' then
   if route=='walk' or route=='dodge' then
    input.left=actor.x>dest+2;input.right=actor.x<dest-2
    if route=='dodge' and t==math.max(begin+2,55) and (input.left or input.right) then C.action(s,'dodge') end
   elseif route=='jump' and t>=math.max(begin+1,40) then
    input.jump=true
    if t==math.max(begin+1,40) then C.action(s,'jump') end
   end
  end
  local before=actor.hp
  C.step(s,1/60,input)
  if actor.hp<before then hits[#hits+1]={t,actor.x,actor.y,before,actor.hp} end
 end
 return hits
end
