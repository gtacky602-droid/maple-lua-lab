return function(C,level,node,seed,xp,skillIDs,upper)
 local s=C.new(12);C.action(s,'story_start');C.grantExp(s,xp,'quest')
 s.weapons={upgrades={},equipped={}}
 local sword=level==13 and 'SW01' or 'SW02'
 if level==38 then s.story.quests['liyue-market-delivery']={status='complete',count=3,cycles=1} end
 s.weapons.upgrades[sword]=level==13 and 3 or 5
 assert(C.canEquipWeapon(s,'traveler',sword));C.setEquippedWeapon(s,'traveler',sword)
 if level==38 then
  for i,pair in ipairs({'hp_crit','atk_crit'}) do
   assert(C.giveArtifact(s,i,58,3,{subpair=pair}))
   local item=s.inventory.items[#s.inventory.items]
   item.enhance,item.owner=4,1
  end
 end
 C.refreshArtifactStats(s,true)
 C.enterStoryNode(s,node)
 local a=s.actors[1]
 C.refreshArtifactStats(s,true);a.hp=a.maxhp;s.actors[2].hp=0;s.holdAllyFire=true
 s.inventory.combatRng=seed
 s.loadout={};for i=1,8 do s.loadout[i]=skillIDs[i] and {skillIDs[i]} or {} end
 local target,dist
 local function score(e) return math.abs(a.x-e.x)+math.abs(a.y-e.y)*.7 end
 for _,e in ipairs(s.enemies) do
  if (not upper or e.spawnId==node..(level==13 and '-7' or '-2')) and e.maxhp==(level==13 and 1130 or 6140) and (not dist or score(e)<dist) then target,dist=e,score(e) end
 end
 assert(target,'target absent') 
 assert(a.atk==(level==13 and 58 or 189),'ATK '..a.atk)
 assert(a.maxhp==(level==13 and 244 or 504),'maxHP '..a.maxhp)
 assert(math.abs(a.critRate-(level==13 and 0 or .08))<.00001, 'crit mismatch')
 local entryY=a.y
 local placement={x=target.x,y=target.y,actorX=a.x,actorY=a.y,platforms=s.platforms}
 if upper then assert(target.y<entryY,'upper target is not elevated') end
 local airborne,landing,firstHitY
 local reactions,team={},{}
 local tick,active,locked,ground,travel=0,0,0,0,0
 local castTick,contactTick,down=nil,nil,false
 local log,casts,pulses,taken,path={},{},{},{},{}
 local chosen={};local counts={}
 local function snap()
  local cd={};for _,k in ipairs(skillIDs) do local key=k=='SK01' and 'skill1' or k=='SK02' and 'skill2' or k;cd[#cd+1]=a.cd[key] or 0 end
  local warning=0;for _,other in ipairs(s.enemies) do if other.hp>0 and math.abs(other.x-a.x)<125 and math.abs(other.y-a.y)<60 then warning=math.max(warning,other.warning or 0) end end
  return {landed=landing or 0,warning=warning,ncd=a.cd.normal or 0,tick=tick,x=a.x,y=a.y,dir=a.dir,hp=a.hp,ground=a.ground,lock=a.lock,cd=cd,ex=target.x,ey=target.y,ehp=target.hp,dead=target.hp<=0,down=down,atk=a.atk,maxhp=a.maxhp}
 end
 -- Only observe production callbacks and their return values; no aim or contact substitution.
 local oldAttack,oldPulse,oldStep=C.attack,C.resolveCast,C.step
 C.attack=function(state,actor,key)
  local hp,all=target.hp,state.hits
  local ok=oldAttack(state,actor,key)
  if state==s and actor==a and ok then
   local damage=math.max(0,hp-target.hp)
   if damage>0 then contactTick=contactTick or tick end
   pulses[#pulses+1]={tick,key,damage,state.hits-all,actor.x,actor.y,target.x,target.y}
   castTick=castTick or tick
   casts[#casts+1]={tick,key,actor.x,actor.y,target.x,target.y,actor.dir}
  end
  return ok
 end
 C.resolveCast=function(state,cast,...)
  local hp=target.hp;local all=state.hits
  local result=oldPulse(state,cast,...)
  if state==s and cast.id==1 then
   local dmg=math.max(0,hp-target.hp)
   if dmg>0 then contactTick=contactTick or tick end
   pulses[#pulses+1]={tick,cast.key or '',dmg,state.hits-all,cast.x,cast.y,target.x,target.y}
  end
  return result
 end
 local kill
 C.step=function(state,dt,input)
  if state~=s then return oldStep(state,dt,input) end
  if target.hp<=0 or a.hp<=0 then return oldStep(state,dt,input) end
  tick=tick+1
  local hp=a.hp;local lockedBefore=a.lock>0
  local prev=state.seq
  local before=target.hp
  local r=oldStep(state,dt,input)
  if not airborne and not a.ground then airborne=tick end
  if not landing and a.ground and math.abs(a.y-target.y)<2 then landing=tick end
  if not firstHitY and before>target.hp then firstHitY=a.y end
  for i=#s.events,1,-1 do
   local evt=s.events[i]
   if evt.seq<=prev then break end
   if evt.kind=='hit' and evt.target==target.id then
    team[evt.actor]=(team[evt.actor] or 0)+evt.value
    if evt.reaction then reactions[#reactions+1]={tick,evt.reaction,evt.value} end
   end
  end
  if lockedBefore then locked=locked+1 end
  if input.attack or lockedBefore or s.macro then active=active+1 end
  if a.ground then ground=ground+1 end
  if input.left or input.right or input.jump or input.down then travel=travel+1 end
  if tick%12==1 then path[#path+1]={tick,a.x,a.y,target.x,target.y,a.hp,target.hp} end
  if a.hp<hp then taken[#taken+1]={tick,hp-a.hp} end
  if a.hp<=0 then down=true end
  if target.hp<=0 then kill=tick end
  return r
 end
 return s,snap,function()
  return {entry=placement,airborne=airborne,landing=landing,firstHitY=firstHitY,reactions=reactions,team=team,site=node,level=level,seed=seed,sword=sword,atk=a.atk,maxhp=a.maxhp,crit=a.critRate,skills=skillIDs,target=target.spawnId,enemy=target.kind,enemyHP=target.maxhp,elapsed=tick,kill=kill,firstCast=castTick,firstHit=contactTick,activeTicks=active,lockedTicks=locked,groundTicks=ground,travelTicks=travel,casts=casts,pulses=pulses,taken=taken,path=path,down=down}
 end
end



