return function(C,s,a,side,first,start,origin,reaction,lag,policy)
 local ready=first+reaction+lag
 -- Estimate arrival from the visible start of the lane and the learned wave speed.
 local arrival=90+math.max(0,math.ceil(((a.x-start)*side-28)/(650/78))-1)
 local jumpAt=math.max(ready+1,arrival-18)
 local dodgeAt=math.max(ready+2,arrival-5)
 local hits={}
 for t=1,169 do
  local input={}
  if t>ready and policy~='idle' then
   if policy=='jump' then
    if t==jumpAt then C.action(s,'jump') end
    input.jump=t>=jumpAt and t<jumpAt+25
   elseif policy=='walk' or policy=='cross' then
    local move=policy=='walk' or t>=dodgeAt-1
    if move then input.left=side>0;input.right=side<0 end
    if policy=='cross' and t==dodgeAt then C.action(s,'dodge') end
   end
  end
  local hp=a.hp
  C.step(s,1/60,input)
  if a.hp<hp then hits[#hits+1]={t,a.x,a.y,hp,a.hp} end
 end
 return hits
end
