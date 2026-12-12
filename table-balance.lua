-- Enemy balance table v2026-11-20 (option B). Loaded only with runtime(table_balance=True).
-- Ordinary HP/ATK/DEF come from the level baseline; boss HP is set on the specs by table_balance.py.
-- Boss attacks are scaled by one coefficient per boss and difficulty; timings and hitboxes stay.
return function(C,config)
 local base=config.base
 local elite=config.elite
 local fieldScale=config.fieldNodes or {}
 local damageActor,enemyHitDamage,frame=C.damageActor,C.enemyHitDamage,C.frame

 local function row(level)
  local lv=math.max(1,math.min(200,math.floor(level or 1)))
  return base[lv]
 end
 C.tableBaseline=row

 function C.applyOrdinaryFieldHp(enemy,node,placement)
  if node.clearedBy or enemy.barrier>0 or placement.questPhase or placement.cargo then return end
  local b=row(enemy.level)
  local isElite=enemy.dailyElite or enemy.expRole=='elite'
  local hpMult,atkMult=1,1
  if isElite then hpMult,atkMult=elite[1],elite[2] end
  -- P0-02: the table class of the placement's name (elite, large/named elite, chapter boss).
  local class=config.classes[config.ordinary[enemy.storyName or ''] or '']
  if class then
   hpMult,atkMult=class[1],class[2]
   enemy.expRole=class[4]
  end
  enemy.rewardMora=C.tableMora(enemy)
  enemy.maxhp=math.floor(b[1]*hpMult+.5);enemy.hp=enemy.maxhp
  enemy.defense=b[3]
  enemy.contactDamage=math.max(1,math.floor(b[2]*atkMult*config.contactMult*100/(100+config.playerDef)))
  enemy.tableContact=true
  enemy.tableBalance=true
 end

 -- P0-03: ordinary Mora round(10 x L^1.3), elite x7, large/named elite x14 (expRole decides).
 local roleMora={elite=7,large_elite=14,chapter_boss=70}
 function C.tableMora(e)
  local lv=math.max(1,math.min(200,math.floor(e.level or 1)))
  return config.mora[lv]*(roleMora[e.expRole or ''] or (e.dailyElite and 7) or 1)
 end
 local creditDefeat=C.creditDefeat
 function C.creditDefeat(s,e,...)
  if e.rewardMora==nil then e.rewardMora=C.tableMora(e) end
  return creditDefeat(s,e,...)
 end

 -- P0-04/05: base HP 120 x character HP factor, character DEF, shields at most 35% of max HP.
 local characters=config.characters
 local function character(s,i) return characters[i==1 and 'traveler' or (s.companion or 'amber')] or characters.traveler end
 C.playerBaseHp=config.baseHp
 function C.playerHpFactor(s,i) return character(s,i)[1] end
 function C.playerDefense(s,a) return character(s,a.id)[2] end
 function C.shieldCap(a) return a.maxhp*config.shieldCap end

 local function bossScale(s,source)
  if source and source.tableContact then return 1 end
  local run=s.endgameRun
  if run and run.kind=='stygian' and run.rules and run.rules.tableAtkScale then return run.rules.tableAtkScale end
  if C.currentWeeklyBoss then
   local slot,spec=C.currentWeeklyBoss(s)
   if slot and slot.mode and slot.mode.tableAtkScale then return slot.mode.tableAtkScale end
   -- Story fight: chapter boss (x100 / x2.4); the two original weekly bosses at x200.
   if slot and not slot.mode and spec and spec.storyAtkScale then return spec.storyAtkScale end
  end
  local node=s.story and s.story.node
  return node and fieldScale[node] or 1
 end
 C.tableDamageScale=bossScale

 function C.damageActor(s,a,amount,source,...)
  if amount and amount>0 then
   local scale=bossScale(s,source)*(100+config.playerDef)/(100+C.playerDefense(s,a))
   if scale~=1 then amount=math.max(1,math.floor(amount*scale+.5)) end
  end
  return damageActor(s,a,amount,source,...)
 end

 function C.enemyHitDamage(s,a,e,mult,element,resist)
  if e.defense==nil and e.level then e.defense=row(e.level)[3] end
  return enemyHitDamage(s,a,e,mult,element,resist)
 end

 -- Weekly per-phase HP: the spec fields are rewritten for the mode that is being spawned, and
 -- put back (lab values) for a story challenge without a ranked mode.
 local function locate(spec,path)
  local dot=path:find('.',1,true)
  if dot then return spec[path:sub(1,dot-1)],path:sub(dot+1) end
  return spec,path
 end
 local function copy(value)
  if type(value)~='table' then return value end
  local out={}
  for i,v in ipairs(value) do out[i]=v end
  return out
 end
 function C.applyWeeklyTablePhase(spec,mode)
  local original=spec.tableOriginal
  if not original then
   original={hp=spec.hp,fields={}}
   for _,path in ipairs(config.phase[spec.controller] or {}) do
    local node,key=locate(spec,path)
    if node then original.fields[path]=copy(node[key]) end
   end
   spec.tableOriginal=original
  end
  local active=mode and mode.tableHp
  local story=not active and spec.storyHp
  spec.hp=active and mode.draftHp or story or original.hp
  for path,value in pairs(original.fields) do
   local node,key=locate(spec,path)
   if node then node[key]=copy(active and mode.tablePhase[path] or story and spec.storyPhase[path] or value) end
  end
 end

 -- A new story starts on SW01 (ATK 6); the actor default is 4 until the first stat refresh.
 local action=C.action
 function C.action(s,name,...)
  local result=action(s,name,...)
  if name=='story_start' then C.refreshArtifactStats(s,true) end
  return result
 end

 function C.frame(s,mode,profile)
  local f=frame(s,mode,profile)
  f.tableBalance=true
  return f
 end
end
