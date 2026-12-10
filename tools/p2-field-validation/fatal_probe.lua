-- An observer outside the original damage function; never changes its arguments or return.
return function(C)
 local strikes={}
 local damage=C.damageActor
 C.damageActor=function(s,a,...)
  local before=a.hp;local seq=s.seq
  local remaining=damage(s,a,...)
  if before>0 and a.hp==0 then
   local events={}
   for _,e in ipairs(s.events) do
    if e.seq>seq and e.kind=='hurt' and e.actor==a.id then
     events[#events+1]={seq=e.seq,actor=e.actor,source=e.target,skill=e.skill,amount=e.value,t=e.t}
    end
   end
   strikes[#strikes+1]={t=s.t,actor=a.id,before=before,after=a.hp,
    hp={s.actors[1].hp,s.actors[2].hp},x=a.x,y=a.y,events=events}
  end
  return remaining
 end
 return strikes
end
