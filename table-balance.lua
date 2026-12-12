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
  enemy.maxhp=math.floor(b[1]*hpMult+.5);enemy.hp=enemy.maxhp
  enemy.defense=b[3]
  enemy.contactDamage=math.max(1,math.floor(b[2]*atkMult*config.contactMult*100/(100+config.playerDef)))
  enemy.tableContact=true
  enemy.tableBalance=true
 end

 local function bossScale(s,source)
  if source and source.tableContact then return 1 end
  local run=s.endgameRun
  if run and run.kind=='stygian' and run.rules and run.rules.tableAtkScale then return run.rules.tableAtkScale end
  if C.currentWeeklyBoss then
   local slot=C.currentWeeklyBoss(s)
   if slot and slot.mode and slot.mode.tableAtkScale then return slot.mode.tableAtkScale end
  end
  local node=s.story and s.story.node
  return node and fieldScale[node] or 1
 end
 C.tableDamageScale=bossScale

 function C.damageActor(s,a,amount,source,...)
  if amount and amount>0 then
   local scale=bossScale(s,source)
   if scale~=1 then amount=math.max(1,math.floor(amount*scale+.5)) end
  end
  return damageActor(s,a,amount,source,...)
 end

 function C.enemyHitDamage(s,a,e,mult,element,resist)
  if e.defense==nil and e.level then e.defense=row(e.level)[3] end
  return enemyHitDamage(s,a,e,mult,element,resist)
 end

 -- Weekly per-phase HP: the spec fields are rewritten for the mode that is being spawned.
 function C.applyWeeklyTablePhase(spec,mode)
  if not mode or not mode.tableHp then return end
  spec.labHp=spec.labHp or spec.hp
  spec.hp=mode.draftHp
  for path,value in pairs(mode.tablePhase or {}) do
   local node,key=spec,path
   local dot=path:find('%.')
   if dot then node,key=spec[path:sub(1,dot-1)],path:sub(dot+1) end
   if type(value)=='table' then
    local copy={}
    for i,v in ipairs(value) do copy[i]=v end
    node[key]=copy
   else node[key]=value end
  end
 end

 function C.frame(s,mode,profile)
  local f=frame(s,mode,profile)
  f.tableBalance=true
  return f
 end
end
