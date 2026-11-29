return function(C,mode,fields)
 local action,frame,credit=C.action,C.frame,C.creditDefeat
 local behavior=mode:gsub('^late%-','')
 local respawn=behavior=='respawn' or behavior=='combined'
 local patrol=behavior=='patrol' or behavior=='combined'

 function C.applyHuntPaceTrial(s,e,n,placement)
  local rule=respawn and fields[n.id]
  local ordinary=e.expRole=='normal' or not (e.expRole or e.storyName)
  if not rule or not ordinary or e.dailyElite or e.barrier>0 or n.clearedBy
      or placement.questPhase or placement.cargo then return end
  e.respawnSeconds=rule.respawnSeconds
  e.huntTrialNode=n.id
  local clocks=s.huntTrialReadyAt
  local readyAt=clocks and clocks[e.spawnId]
  if readyAt and readyAt>s.t then
   e.hp,e.respawn=0,readyAt-s.t
  end
 end

 function C.creditDefeat(s,e,owner)
  if e.huntTrialNode and s.story and s.story.node==e.huntTrialNode then
   s.huntTrialReadyAt=s.huntTrialReadyAt or {}
   s.huntTrialReadyAt[e.spawnId]=s.t+e.respawnSeconds
  end
  return credit(s,e,owner)
 end

 function C.huntPatrolTarget(s,a)
  if not patrol or not s.auto or a.id~=s.active or not s.story or not s.story.active then return end
  local node=s.story.node
  local rule=fields[node]
  if not rule then return end
  local left,right=rule.patrol[1],rule.patrol[2]
  local state=s.huntPatrol
  if not state or state.node~=node or state.actor~=a.id or state.entered~=s.storyEnteredAt then
   state={node=node,actor=a.id,entered=s.storyEnteredAt,target=a.x<(left+right)/2 and right or left}
   s.huntPatrol=state
  end
  if math.abs(a.x-state.target)<=8 then state.target=state.target==right and left or right end
  return state.target
 end

 function C.action(s,key)
  local result=action(s,key)
  if key=='auto' and not s.auto then s.huntPatrol=nil end
  return result
 end

 function C.frame(s,...)
  local f=frame(s,...)
  local rule=s.story and s.story.active and fields[s.story.node]
  local bounds=rule and patrol and rule.patrol
  f.huntPaceTrial={mode=mode,respawnSeconds=rule and respawn and rule.respawnSeconds or nil,
   patrolLeft=bounds and bounds[1] or nil,patrolRight=bounds and bounds[2] or nil}
  return f
 end
end
