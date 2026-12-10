-- Observe the original contact routine at the same simulation phase as its
-- near check, after actor movement and before any decoy moves the enemy.
return function(C)
 local previous=C.advanceEnemies
 C.advanceEnemies=function(s,dt,...)
  local audit=s.chapterContactAudit
  if not audit then return previous(s,dt,...) end
  local chief,hero=audit.enemy,s.actors[1]
  local pending=chief.hp>0 and (chief.warning or 0)>0
  local alive=hero.hp>0
  local within=alive and math.abs(chief.x-hero.x)<60 and math.abs(chief.y-hero.y)<45
  if chief.hp>0 and alive and (audit.inCombat or math.abs(chief.x-hero.x)<=125) then
   audit.inCombat=true
   audit.metrics.combatFrames=audit.metrics.combatFrames+1
   if within then audit.metrics.inRangeFrames=audit.metrics.inRangeFrames+1 end
  end
  previous(s,dt,...)
  if pending and chief.hp>0 and (chief.warning or 0)<=0 then
   local m=audit.metrics
   m.releases=m.releases+1
   if alive then m.travelerAlive=m.travelerAlive+1 end
   if within then m.travelerWithin=m.travelerWithin+1 end
  end
 end
end
