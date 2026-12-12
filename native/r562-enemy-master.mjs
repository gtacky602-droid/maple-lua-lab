import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { tableModule, tableSettings } from './r557-enemy-balance.mjs';

// R562: enemy master (ChatGPT design audit 2026-12-12, P0-01/02/03/06; lab: enemy_master.py,
// design: docs/balance/ENEMY_MASTER_20261212.md). Replaces the R557 table-balance module:
//  - field bosses / local legends: level, HP, ATK coefficient, Mora and kill EXP from their table row
//    (守護者・堕天 Lv18 -> 175, 魔像レガトゥス 92 -> 160, ...). Kill EXP is fixed (fixedKillXp).
//  - weekly bosses: every difficulty at Lv40/100/160/180 with the table's EXP/first EXP and Mora on the
//    table's reward cycle; the story fight is a chapter boss (HP x100, ATK x2.4 at the story level);
//    the two original weekly bosses are weekly bosses (x200) at their table level with table EXP.
//  - Stygian: every match at Lv160/175/190/200 (HP, EXP, Mora, artifact level, time limit 300-540 s
//    where a match has one).
//  - ordinary placements: table class by name (精鋭 x8/x1.5, 大型・名前付き精鋭 x16/x1.8, 章ボス
//    x100/x2.4) with its EXP role; Mora round(10 x L^1.3) x 1/7/14/70.
// MAPLE_TABLE_OFF=true still leaves the R556 behaviour.

const lua = value => {
  if (value === null || value === undefined) return 'nil';
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : String(+value.toFixed(6));
  if (typeof value === 'string') return JSON.stringify(value);
  if (typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) return '{' + value.map(lua).join(',') + '}';
  return '{' + Object.entries(value).map(([k, v]) => '[' + JSON.stringify(k) + ']=' + lua(v)).join(',') + '}';
};

export function masterSettings(lab) {
  const file = path.join(lab, 'content/balance/native-enemy-master-20261212.json');
  const settings = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.equal(settings.mora.length, 200);
  return settings;
}

export function masterModule(old, M) {
  const T = {base: old.base, weapons: old.weapons, elite: old.elite, contactMult: old.contactMult,
    playerDef: old.playerDef, reference: old.reference, phase: old.phase, proportional: old.proportional,
    field: M.field, weekly: M.weekly, stygian: M.stygian, ordinary: M.ordinary, classes: M.classes, mora: M.mora};
  return `modules["table-balance"]=function()
return function(C)
local T=${lua(T)}
local off=rawget(_G,'MAPLE_TABLE_OFF')
C.tableBalance=not off
local base,fieldNodes=T.base,{}
local function row(lv) lv=math.max(1,math.min(200,math.floor(tonumber(lv)or 1)));return base[lv] end
local function locate(spec,p) local d=p:find('.',1,true);if d then return spec[p:sub(1,d-1)],p:sub(d+1) end;return spec,p end
local function copy(v) if type(v)~='table' then return v end;local o={};for i,x in ipairs(v)do o[i]=x end;return o end
local function scaled(spec,fields,total)
 local ratio=total/spec.hp
 local phase={}
 for _,p in ipairs(fields)do
  local node,key=locate(spec,p)
  local v=node and node[key]
  if type(v)=='table' then
   local parts,sum,want={},0,0
   for i,x in ipairs(v)do parts[i]=math.floor(x*ratio+.5);sum=sum+parts[i];want=want+x end
   parts[#parts]=parts[#parts]+math.floor(want*ratio+.5)-sum
   phase[p]=parts
  elseif type(v)=='number' then phase[p]=math.floor(v*ratio+.5) end
 end
 return phase
end
C.tableBaseline=row
local roleMora={elite=7,large_elite=14,chapter_boss=70}
function C.tableMora(e)
 local lv=math.max(1,math.min(200,math.floor(tonumber(e.level)or 1)))
 return T.mora[lv]*(roleMora[e.expRole or ''] or (e.dailyElite and 7) or 1)
end
function C.tableWeapons(cfg)
 if off then return end
 for _,item in ipairs(cfg.items)do local v=T.weapons[item.id];if v then item.atk=v end end
end
function C.tableField(specs)
 if off then return end
 for _,spec in ipairs(specs)do
  local m=T.field[spec.id]
  if m then
   local ratio=m[2]/spec.hp
   spec.labLevel=spec.level;spec.level=m[1]
   spec.baseHp=spec.hp;spec.hp=m[2]
   spec.mora=m[4];spec.tableXp=m[5]
   local p=T.proportional[spec.controller]
   local t=p and spec[p[1]]
   if t then for _,k in ipairs(p[2])do if t[k] then t[k]=math.floor(t[k]*ratio+.5) end end end
   spec.tableAtkScale=m[3]
  else spec.tableAtkScale=T.reference end
  spec.tableDefense=row(spec.level)[3]
  if spec.node then fieldNodes[spec.node]=spec.tableAtkScale end
 end
end
function C.tableWeekly(specs)
 if off then return end
 for _,spec in ipairs(specs)do
  local fields=T.phase[spec.controller] or {}
  local m=T.weekly[spec.id]
  if m then
   spec.storyHp=m.story[1];spec.storyAtkScale=m.story[2]
   spec.storyPhase=scaled(spec,fields,m.story[1])
   if m.kill then spec.mora=m.kill[1];spec.tableXp=m.kill[2] end
   for _,mode in ipairs(spec.modes or {})do
    local v=m.modes and m.modes[mode.id]
    if v then
     mode.level=v[1];mode.draftHp=v[2];mode.tableHp=true;mode.attackFactor=1
     mode.tablePhase=scaled(spec,fields,v[2]);mode.tableAtkScale=v[3]
     mode.xp=v[4];mode.firstXp=v[5];mode.mora=v[6];mode.firstMora=v[7]
    end
   end
  end
 end
end
function C.tableStygian(matches)
 if off then return end
 for key,match in pairs(matches)do
  local m=T.stygian[key] or {}
  for _,mode in ipairs(match.modes or {})do
   local v=m[mode.id]
   if v then
    local total=v[2]
    if type(mode.secondHp)=='number' and mode.secondHp>0 then
     local first=math.floor(total*(mode.hp/(mode.hp+mode.secondHp))+.5)
     mode.secondHp=total-first;mode.hp=first
    else mode.hp=total end
    mode.labLevel=mode.level;mode.level=v[1]
    mode.draftHp=true;mode.tableHp=true
    if mode.damageScale~=nil then mode.damageScale=1 end
    mode.tableAtkScale=v[3]
    mode.xp=v[4];mode.firstXp=v[5];mode.mora=v[6];mode.firstMora=v[7];mode.itemLevel=v[8]
    if v[9]>0 and mode.limit then mode.limit=v[9] end
   end
  end
 end
end
function C.applyWeeklyTablePhase(spec,mode)
 if off then return end
 local original=spec.tableOriginal
 if not original then
  original={hp=spec.hp,fields={}}
  for _,p in ipairs(T.phase[spec.controller] or {})do
   local node,key=locate(spec,p)
   if node then original.fields[p]=copy(node[key]) end
  end
  spec.tableOriginal=original
 end
 local active=mode and mode.tableHp
 local story=not active and spec.storyHp
 spec.hp=active and mode.draftHp or story or original.hp
 for p,v in pairs(original.fields)do
  local node,key=locate(spec,p)
  if node then node[key]=copy(active and mode.tablePhase[p] or story and spec.storyPhase[p] or v) end
 end
end
function C.tableDamageScale(s,source)
 if off or (source and source.tableContact) then return 1 end
 local run=s.endgameRun
 if run and run.kind=='stygian' and run.rules and run.rules.tableAtkScale then return run.rules.tableAtkScale end
 if C.currentWeeklyBoss then
  local slot,spec=C.currentWeeklyBoss(s)
  if slot and slot.mode and slot.mode.tableAtkScale then return slot.mode.tableAtkScale end
  if slot and not slot.mode and spec and spec.storyAtkScale then return spec.storyAtkScale end
 end
 local node=s.story and s.story.node
 return node and fieldNodes[node] or 1
end
function C.tableInstall()
 if off then return end
 local damageActor,enemyHitDamage,creditDefeat=C.damageActor,C.enemyHitDamage,C.creditDefeat
 function C.applyOrdinaryFieldHp(enemy,node,placement)
  if node.clearedBy or (enemy.barrier or 0)>0 or placement.questPhase or placement.cargo then return end
  local b=row(enemy.level)
  local hm,am=1,1
  if enemy.dailyElite or enemy.expRole=='elite' then hm,am=T.elite[1],T.elite[2] end
  local class=T.classes[T.ordinary[enemy.storyName or ''] or '']
  if class then hm,am=class[1],class[2];enemy.expRole=class[4] end
  enemy.rewardMora=C.tableMora(enemy)
  enemy.maxhp=math.floor(b[1]*hm+.5);enemy.hp=enemy.maxhp;enemy.defense=b[3]
  enemy.contactDamage=math.max(1,math.floor(b[2]*am*T.contactMult*100/(100+T.playerDef)))
  enemy.tableContact=true;enemy.tableBalance=true
 end
 function C.creditDefeat(s,e,...)
  if e.rewardMora==nil then e.rewardMora=C.tableMora(e) end
  return creditDefeat(s,e,...)
 end
 function C.damageActor(s,a,amount,source,...)
  if amount and amount>0 then
   local scale=C.tableDamageScale(s,source)
   if scale~=1 then amount=math.max(1,math.floor(amount*scale+.5)) end
  end
  return damageActor(s,a,amount,source,...)
 end
 local action=C.action
 function C.action(s,name,...)
  local result=action(s,name,...)
  if name=='story_start' then C.refreshArtifactStats(s,true) end
  return result
 end
 function C.enemyHitDamage(s,a,e,...)
  if e.defense==nil and e.level then e.defense=row(e.level)[3] end
  return enemyHitDamage(s,a,e,...)
 end
end
end
end
`;
}

export function installEnemyMaster(src, lab, oldLab = lab) {
  const old = tableSettings(oldLab);
  const master = masterSettings(lab);
  const out = new Map();
  const edit = (name, pairs) => {
    let text = out.get(name) ?? src.get(name);
    assert(text !== undefined, name);
    for (const [from, to] of pairs) {
      const count = text.split(from).length - 1;
      assert.equal(count, 1, `${name}: ${from.slice(0, 80)}`);
      text = text.replace(from, () => to);
    }
    out.set(name, text);
  };
  // The R557 module as R561 carries it (its weapon list is overridden later by R559/R561 and is kept).
  {
    const text = src.get('MapleLogic000');
    const start = text.indexOf('modules["table-balance"]=function()');
    assert(start >= 0 && text.indexOf('modules["table-balance"]=function()', start + 1) < 0);
    const install = text.indexOf('function C.tableInstall()', start);
    const tail = '\nend\nend\nend\n';
    const end = text.indexOf(tail, install) + tail.length;
    assert(install > start && end > install);
    const segment = text.slice(start, end);
    const weapons = segment.match(/\["weapons"\]=\{([^}]*)\}/)[1];
    const kept = Object.fromEntries([...weapons.matchAll(/\["(SW\d+)"\]=(\d+)/g)].map(m => [m[1], Number(m[2])]));
    assert.equal(segment.split('\n').length, tableModule({...old, weapons: kept}).split('\n').length);
    out.set('MapleLogic000', text.slice(0, start) + masterModule({...old, weapons: kept}, master) + text.slice(end));
  }
  // Field boss kill EXP from the table row.
  edit('MapleLogic009', [[`rewardMora=c.mora,expRole=c.expRole or'field_boss'`,
    `rewardMora=c.mora,fixedKillXp=c.tableXp,expRole=c.expRole or'field_boss'`]]);
  // Original weekly bosses (no difficulty): kill EXP from the table row.
  edit('MapleLogic012', [[`hp=hp,maxhp=hp,level=spec.level,rewardMora=spec.mora,expRole=spec.expRole,`,
    `hp=hp,maxhp=hp,level=spec.level,rewardMora=spec.mora,fixedKillXp=not b.mode and spec.original and spec.tableXp or nil,expRole=spec.expRole,`]]);
  return out;
}
