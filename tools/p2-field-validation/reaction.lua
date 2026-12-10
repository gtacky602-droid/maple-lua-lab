-- Observe the shipping aura, reaction and hit callbacks. Only the fixture's
-- initial party HP and the attack-hold menu state are set before the replay.
return function(C,s,finish)
 local ally=s.actors[2];ally.hp=ally.maxhp
 assert((s.companion or 'amber')=='amber')
 s.holdAllyFire=false
 local target
 for _,e in ipairs(s.enemies) do if e.spawnId=='sites-hunt-7218-1' then target=e end end
 assert(target)
 local logs,hits,killed={},{},{}
 local closed=false
 local lastTrigger,sourceForSeq=nil,{}
 local start=s.t
 local oldApply,oldRecord,oldStep=C.afterElementHit,C.recordElementReaction,C.step
 C.recordElementReaction=function(state,kind,element,owner,prior,id)
  oldRecord(state,kind,element,owner,prior,id)
  if state==s and not closed then
   lastTrigger=id
   logs[#logs+1]={time=state.t-start,kind=kind,element=element,owner=owner,auraOwner=prior and prior.owner,id=id}
  end
 end
 C.afterElementHit=function(state,cast,e,element)
  local prior=e.aura
  local result=oldApply(state,cast,e,element)
  if state==s and not closed and e.aura and e.aura~=prior then
   logs[#logs+1]={time=state.t-start,kind='apply',element=e.aura.element,owner=e.aura.owner,id=e.id,key=cast.key}
  end
  return result
 end
 local oldResolve=C.resolveCast
 C.resolveCast=function(state,cast,...)
  if state~=s or closed or not cast.reaction then return oldResolve(state,cast,...) end
  local first,trigger=state.seq,lastTrigger
  local result=oldResolve(state,cast,...)
  for _,ev in ipairs(state.events) do
   if ev.seq>first and ev.kind=='hit' and ev.reaction then sourceForSeq[ev.seq]=trigger end
  end
  return result
 end
 local seq=s.seq
 local function collect(state)
  if closed then return end
  for _,ev in ipairs(state.events) do
   if ev.seq>seq then
    if ev.kind=='hit' then
     hits[#hits+1]={seq=ev.seq,time=ev.t-start,actor=ev.actor,id=ev.target,value=ev.value,element=ev.element,key=ev.skill,reaction=ev.reaction,trigger=sourceForSeq[ev.seq]}
    elseif ev.kind=='kill' then
     killed[#killed+1]={seq=ev.seq,actor=ev.actor,id=ev.target,time=ev.t-start}
    end
   end
  end
  seq=state.seq;closed=target.hp<=0
 end
 C.step=function(state,dt,input)
  if state~=s then return oldStep(state,dt,input) end
  collect(state)
  if target.hp<=0 then return oldStep(state,dt,input) end
  local r=oldStep(state,dt,input);collect(state);return r
 end
 return function()
  collect(s)
  local r=finish()
  if target.hp<=0 and not r.kill then r.kill=r.elapsed end
  r.duo={ally='amber',active=s.active,held=s.holdAllyFire,allyAtk=ally.atk,allyHP=ally.maxhp,
   endAllyHP=ally.hp,endTravelerHP=s.actors[1].hp,targetId=target.id,targetHP=target.hp,
   reactions=logs,hits=hits,kills=killed}
  return r
 end
end



