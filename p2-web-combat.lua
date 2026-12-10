-- Install after ordinary combat and controller setup, in the five-site Web trial only.
return function(C,weeklyId,weeklySaveHp,weeklyRule,match,rank,stygianRule)
 local damage,new,restore,action,step,grant=C.damageActor,C.new,C.restore,C.action,C.step,C.grantExp
 function C.damageActor(s,a,amount,source,...)
  if source and amount>0 then
   local run=s.endgameRun
   local rule
   if run and run.match==match and run.rules.id==rank and run.boss and source.id==run.boss.id then
    rule=stygianRule
   elseif s.weeklySlots and s.weeklySlots[weeklyId] then
    local primary=s.weeklySlots[weeklyId].primary
    if primary and source.id==primary.id then rule=weeklyRule end
   end
   if rule then amount=math.min(rule.per_hit_cap,math.floor(amount*rule.damage_scale)) end
  end
  return damage(s,a,amount,source,...)
 end
 local function sync(s)
  local level=s.progression and s.progression.level
  if level and s.p2StatLevel~=level then
   C.refreshArtifactStats(s)
   s.p2StatLevel=level
  end
  return s
 end
 function C.new(...) return sync(new(...)) end
 function C.restore(...) return sync(restore(...)) end
 function C.action(s,key) local result=action(s,key);sync(s);return result end
 function C.step(s,dt,input) sync(s);return step(s,dt,input) end
 function C.grantExp(s,...) grant(s,...);sync(s) end
 local checkpoint=C.checkpoint
 function C.checkpoint(s)
  local saved=checkpoint(s)
  local slot=saved and saved.weeklyBosses and saved.weeklyBosses[weeklyId]
  -- The existing save format records full HP as a respawn marker, including during a fight.
  if slot and slot.waitTicks==0 then slot.hp=weeklySaveHp end
  return saved
 end
end
