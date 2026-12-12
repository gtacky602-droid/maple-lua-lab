import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

// R557: enemy balance table v2026-11-20 with the option-B player curves (main design:
// docs/balance/PLAYER_GROWTH_OPTION_B_20261212.md, lab: runtime(table_balance=True)).
//
//  - Ordinary/elite enemies: HP, contact damage and DEF from the level baseline
//    (the empty C.applyOrdinaryFieldHp hook in the story spawner is filled in).
//  - Field bosses: HP = 45 (legend 32) x baseline HP at the spec level.
//  - Weekly bosses: per-difficulty HP = 200 x baseline HP at the mode level, phase HP scaled with
//    it, attackFactor = 1 for every difficulty.
//  - Stygian: HP = 135/180/225/270 (Ronova 225/270/337.5/405) x baseline at the mode level,
//    Rerir split into its two halves; damageScale is replaced by the coefficient below.
//  - Boss attacks: one coefficient per boss x difficulty (table mean hit / lab mean hit),
//    applied to damage the party takes during that fight. Timings, hitboxes and patterns stay.
//  - Weapons: base ATK SW01-SW08 from content/balance/player-growth-20261212.json; stats are
//    refreshed after story_start so a new story starts at SW01's ATK 6 (the actor default is 4).
//  - Damage numbers and HP text read 万/億.
//  - MapleLogic009 field-boss save rescale divides before it multiplies (int64 overflow).
//  - Level cap 80 -> 200 for a new story and for a restored save (user decision 2026-12-12). A save
//    that sat at the old cap keeps the EXP it earned there in overflowXp; on restore that EXP is
//    paid into levels as the lab's uncapped Lv200 route would have (C.releaseCappedExp).
// Fields that hold counts (loom shuttleHP, apep wallHp, heretic anchors, narwhal eye/core hits,
// primal fire objects, config-device summons) are not touched.
// Test-only switch: a global MAPLE_TABLE_OFF=true before the scripts load leaves R556 behaviour.

const lua = value => {
  if (value === null || value === undefined) return 'nil';
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : String(+value.toFixed(6));
  if (typeof value === 'string') return JSON.stringify(value);
  if (typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) return '{' + value.map(lua).join(',') + '}';
  return '{' + Object.entries(value).map(([k, v]) => '[' + JSON.stringify(k) + ']=' + lua(v)).join(',') + '}';
};

export function tableSettings(lab) {
  const file = path.join(lab, 'content/balance/native-table-balance-20261212.json');
  const settings = JSON.parse(fs.readFileSync(file, 'utf8'));
  assert.equal(settings.base.length, 200);
  return settings;
}

export function tableModule(settings) {
  const T = {base: settings.base, weapons: settings.weapons, elite: settings.elite, contactMult: settings.contactMult,
    playerDef: settings.playerDef, reference: settings.reference, fieldHp: settings.fieldHp, weeklyHp: settings.weeklyHp,
    stygianHp: settings.stygianHp, ronovaHp: settings.ronovaHp, phase: settings.phase, proportional: settings.proportional,
    field: settings.field, weekly: settings.weekly, stygian: settings.stygian};
  return `modules["table-balance"]=function()
return function(C)
local T=${lua(T)}
local off=rawget(_G,'MAPLE_TABLE_OFF')
C.tableBalance=not off
local base,fieldNodes=T.base,{}
local function row(lv) lv=math.max(1,math.min(200,math.floor(tonumber(lv)or 1)));return base[lv] end
local function hpAt(lv,m) return math.floor(row(lv)[1]*m+.5) end
local function locate(spec,p) local d=p:find('.',1,true);if d then return spec[p:sub(1,d-1)],p:sub(d+1) end;return spec,p end
local function copy(v) if type(v)~='table' then return v end;local o={};for i,x in ipairs(v)do o[i]=x end;return o end
C.tableBaseline=row
function C.tableWeapons(cfg)
 if off then return end
 for _,item in ipairs(cfg.items)do local v=T.weapons[item.id];if v then item.atk=v end end
end
function C.tableField(specs)
 if off then return end
 for _,spec in ipairs(specs)do
  local legend=spec.id:sub(1,7)=='legend-'
  local hp=hpAt(spec.level,legend and T.fieldHp.legend or T.fieldHp.fieldBoss)
  local ratio=hp/spec.hp
  spec.baseHp=spec.hp;spec.hp=hp
  local p=T.proportional[spec.controller]
  local t=p and spec[p[1]]
  if t then for _,k in ipairs(p[2])do if t[k] then t[k]=math.floor(t[k]*ratio+.5) end end end
  spec.tableAtkScale=T.field[spec.id] or T.reference
  spec.tableDefense=row(spec.level)[3]
  if spec.node then fieldNodes[spec.node]=spec.tableAtkScale end
 end
end
function C.tableWeekly(specs)
 if off then return end
 for _,spec in ipairs(specs)do
  local fields=T.phase[spec.controller] or {}
  local scales=T.weekly[spec.id]
  for _,mode in ipairs(spec.modes or {})do
   local total=hpAt(mode.level,T.weeklyHp)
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
   mode.draftHp=total;mode.tableHp=true;mode.attackFactor=1;mode.tablePhase=phase
   mode.tableAtkScale=scales and scales[mode.id] or T.reference
  end
 end
end
function C.tableStygian(matches)
 if off then return end
 for key,match in pairs(matches)do
  local mult=key=='ronova' and T.ronovaHp or T.stygianHp
  local scales=T.stygian[key]
  for _,mode in ipairs(match.modes or {})do
   local total=hpAt(mode.level,mult[mode.id] or T.stygianHp.normal)
   if type(mode.secondHp)=='number' and mode.secondHp>0 then
    local first=math.floor(total*(mode.hp/(mode.hp+mode.secondHp))+.5)
    mode.secondHp=total-first;mode.hp=first
   else mode.hp=total end
   mode.draftHp=true;mode.tableHp=true
   if mode.damageScale~=nil then mode.damageScale=1 end
   mode.tableAtkScale=scales and scales[mode.id] or T.reference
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
 spec.hp=active and mode.draftHp or original.hp
 for p,v in pairs(original.fields)do
  local node,key=locate(spec,p)
  if node then node[key]=copy(active and mode.tablePhase[p] or v) end
 end
end
function C.tableDamageScale(s,source)
 if off or (source and source.tableContact) then return 1 end
 local run=s.endgameRun
 if run and run.kind=='stygian' and run.rules and run.rules.tableAtkScale then return run.rules.tableAtkScale end
 if C.currentWeeklyBoss then
  local slot=C.currentWeeklyBoss(s)
  if slot and slot.mode and slot.mode.tableAtkScale then return slot.mode.tableAtkScale end
 end
 local node=s.story and s.story.node
 return node and fieldNodes[node] or 1
end
function C.tableInstall()
 if off then return end
 local damageActor,enemyHitDamage=C.damageActor,C.enemyHitDamage
 function C.applyOrdinaryFieldHp(enemy,node,placement)
  if node.clearedBy or (enemy.barrier or 0)>0 or placement.questPhase or placement.cargo then return end
  local b=row(enemy.level)
  local hm,am=1,1
  if enemy.dailyElite or enemy.expRole=='elite' then hm,am=T.elite[1],T.elite[2] end
  enemy.maxhp=math.floor(b[1]*hm+.5);enemy.hp=enemy.maxhp;enemy.defense=b[3]
  enemy.contactDamage=math.max(1,math.floor(b[2]*am*T.contactMult*100/(100+T.playerDef)))
  enemy.tableContact=true;enemy.tableBalance=true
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

const RELEASE = `-- R557: EXP banked at the old Lv80 cap goes back into levels once the cap is 200.
function C.releaseCappedExp(s)
 local p=s.progression
 if not p or (p.overflowXp or 0)<=0 then return 0 end
 local cap=p.contentCap or 200
 if p.level>=cap then return 0 end
 local before=p.level
 p.xp=p.xp+p.overflowXp;p.overflowXp=0
 while p.level<cap and p.xp>=C.expNeeded(p.level) do p.xp=p.xp-C.expNeeded(p.level);p.level=p.level+1 end
 if p.level==cap then p.overflowXp=p.xp;p.xp=0 end
 return p.level-before
end
`;

const FORMAT = `-- 1万 and above read as 万/億 (12.3万, 4567万, 1.23億, 60.2億); "123456!" crit strings too.
function C.formatBig(n)
 local suffix=''
 if type(n)=='string' then
  local digits,mark=n:match('^(%d+)(!?)$')
  if not digits then return n end
  n,suffix=tonumber(digits),mark
 end
 if type(n)~='number' then return tostring(n) end
 local sign=n<0 and '-' or '';n=math.abs(n)
 local function trim(t) return (t:gsub('%.?0+$','')) end
 local text
 if n<10000 then text=tostring(math.floor(n))
 elseif n<100000 then text=trim(string.format('%.1f',math.floor(n/1000)/10))..'万'
 elseif n<100000000 then text=math.floor(n/10000)..'万'
 elseif n<1000000000 then text=trim(string.format('%.2f',math.floor(n/1000000)/100))..'億'
 elseif n<10000000000 then text=trim(string.format('%.1f',math.floor(n/10000000)/10))..'億'
 else text=math.floor(n/100000000)..'億' end
 return sign..text..suffix
end
`;

export function installEnemyBalance(src, settings) {
  const out = new Map();
  const edit = (name, pairs) => {
    let text = out.get(name) ?? src.get(name);
    assert(text !== undefined, name);
    for (const [old, replacement] of pairs) {
      const count = text.split(old).length - 1;
      assert.equal(count, 1, `${name}: ${old.slice(0, 80)}`);
      text = text.replace(old, () => replacement);
    }
    out.set(name, text);
  };
  // Core: number formatting and the module.
  const core = src.get('MapleLogic000');
  assert(core.endsWith('\nend\nend\n') || core.endsWith('\nend\nend'), 'MapleLogic000 tail');
  edit('MapleLogic000', [
    [`local function al(s,e,n,color)
if #s.numbers>=80 then table.remove(s.numbers,1)end
s.numbers[#s.numbers+1]={x=e.x+(s.hits%5)*8,y=e.y-45-(s.hits%4)*15,text=tostring(n),life=.8,color=color}`,
     `${FORMAT}${RELEASE}local function al(s,e,n,color)
if #s.numbers>=80 then table.remove(s.numbers,1)end
s.numbers[#s.numbers+1]={x=e.x+(s.hits%5)*8,y=e.y-45-(s.hits%4)*15,text=C.formatBig(n),life=.8,color=color}`],
  ]);
  {
    const text = out.get('MapleLogic000');
    const cut = text.lastIndexOf('\nend');
    out.set('MapleLogic000', text.slice(0, cut) + '\n' + tableModule(settings) + text.slice(cut));
  }
  // Field boss save rescale: divide first (HP x HP overflows int64 above ~3.04e9).
  edit('MapleLogic009', [[`math.floor(hp*c.hp/previousMax+.5)`, `math.floor(hp/previousMax*c.hp+.5)`]]);
  // Weekly spawn: per-mode HP and phase HP.
  edit('MapleLogic012', [[`local function D(s,spec,b)
local hp=b.mode and b.mode.draftHp or spec.hp`, `local function D(s,spec,b)
if C.applyWeeklyTablePhase then C.applyWeeklyTablePhase(spec,b.mode)end
local hp=b.mode and b.mode.draftHp or spec.hp`]]);
  // Data hooks before the installers read the specs; wrappers after every module is installed.
  edit('MapleInit005', [[`refs[489]=(refs[485])(refs[1],refs[486],refs[488])`,
    `;(modules["table-balance"]())(refs[1]);refs[1].tableField(refs[486])
refs[489]=(refs[485])(refs[1],refs[486],refs[488])`]]);
  edit('MapleInit006', [
    [`refs[549]=(refs[546])(refs[1],refs[547],refs[548])`, `refs[1].tableWeekly(refs[547])
refs[549]=(refs[546])(refs[1],refs[547],refs[548])`],
    [`refs[603]=(refs[598])(refs[1],refs[599],refs[600],refs[601],refs[602])`,
     `refs[1].tableWeekly(refs[600]);refs[1].tableStygian(refs[601])
refs[603]=(refs[598])(refs[1],refs[599],refs[600],refs[601],refs[602])`],
  ]);
  edit('MapleInit007', [
    [`refs[617]=(refs[615])(refs[1],refs[616])`, `refs[1].tableWeapons(refs[616])
refs[617]=(refs[615])(refs[1],refs[616])`],
    [`ctx.C=refs[1]\nend`, `refs[1].tableInstall()\nctx.C=refs[1]\nend`],
  ]);
  // HUD text and the level cap.
  edit('MapleView', [
    [`s=C.new(8);C.action(s,'story_start');C.setContentLevelCap(s,80)`, `s=C.new(8);C.action(s,'story_start');C.setContentLevelCap(s,200)`],
    [`not C.setContentLevelCap(restored,80) then return false end`, `not C.setContentLevelCap(restored,200) then return false end
 C.releaseCappedExp(restored)
 if C.refreshArtifactStats then C.refreshArtifactStats(restored,true) end`],
    [`write('PlayerHUD','HPText',string.format('HP   %d / %d',math.ceil(a.hp),a.maxhp))`,
     `write('PlayerHUD','HPText','HP   '..C.formatBig(math.ceil(a.hp))..' / '..C.formatBig(a.maxhp))`],
    [`say('Info',canopy.name..'　HP '..math.max(0,math.ceil(canopy.hp))..' / '..canopy.maxhp)`,
     `say('Info',canopy.name..'　HP '..C.formatBig(math.max(0,math.ceil(canopy.hp)))..' / '..C.formatBig(canopy.maxhp))`],
    [`title=enemy.storyName..'　HP '..math.ceil(enemy.hp)..' / '..enemy.maxhp`,
     `title=enemy.storyName..'　HP '..C.formatBig(math.ceil(enemy.hp))..' / '..C.formatBig(enemy.maxhp)`],
  ]);
  return out;
}
