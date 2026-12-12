import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

// R563: companion weapons and the common damage-taken rule (ChatGPT design audit 2026-12-12, P0-04/05;
// lab: table_balance.py, table-balance.lua, weapons.lua, artifacts.lua; data:
// content/balance/companion-weapons-20261212.json, content/balance/player-defense-20261212.json).
//  - 50 companion weapons (10 tiers x 5 weapon types), owned from their unlock level, companions only,
//    appended to the weapon list by C.tableWeapons (MAPLE_TABLE_OFF leaves the list as it was).
//  - max HP = floor((120 + flower HP) x (1 + HP%) x character HP factor) (was 140 + flower HP).
//  - damage taken x (100 + 50) / (100 + character DEF): the table's hits assume DEF 50.
//  - SK06 rock wall and SK20 water shield at most 35% of the caster's max HP.
//  - Stygian: attackScale (a second multiplier on top of the table ATK) is 1 when the table is on.
// The save word list does not change: new weapon ids are saved as plain strings.

const lua = value => {
  if (typeof value === 'number') return String(value);
  if (typeof value === 'string') return JSON.stringify(value);
  if (typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) return '{' + value.map(lua).join(',') + '}';
  return '{' + Object.entries(value).map(([k, v]) => '[' + JSON.stringify(k) + ']=' + lua(v)).join(',') + '}';
};

export function defenseSettings(lab) {
  const read = name => JSON.parse(fs.readFileSync(path.join(lab, 'content/balance', name), 'utf8'));
  const defense = read('player-defense-20261212.json');
  const weapons = read('companion-weapons-20261212.json').items;
  assert.equal(weapons.length, 50);
  return {defense, weapons};
}

export function installCompanionDefense(src, lab) {
  const {defense, weapons} = defenseSettings(lab);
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
  const D = {baseHp: defense.baseHp, tableDef: defense.tableDef, shieldCap: defense.shieldCap, characters: defense.characters};
  edit('MapleLogic000', [
    // table-balance module (R562)
    [`function C.tableWeapons(cfg)
 if off then return end
 for _,item in ipairs(cfg.items)do local v=T.weapons[item.id];if v then item.atk=v end end
end`, `function C.tableWeapons(cfg)
 if off then return end
 for _,item in ipairs(cfg.items)do local v=T.weapons[item.id];if v then item.atk=v end end
 for _,v in ipairs(${lua(weapons.map(w => [w.id, w.name, w.type, w.atk, w.upgradeMora, w.unlockLevel]))})do
  cfg.items[#cfg.items+1]={id=v[1],name=v[2],type=v[3],atk=v[4],upgradeMora=v[5],unlockLevel=v[6],companionOnly=true}
 end
end`],
    [`    if mode.damageScale~=nil then mode.damageScale=1 end
    mode.tableAtkScale=v[3]`, `    if mode.damageScale~=nil then mode.damageScale=1 end
    if mode.attackScale~=nil then mode.attackScale=1 end
    mode.tableAtkScale=v[3]`],
    [`function C.tableInstall()
 if off then return end
 local damageActor,enemyHitDamage,creditDefeat=C.damageActor,C.enemyHitDamage,C.creditDefeat`,
    `function C.tableInstall()
 if off then return end
 local damageActor,enemyHitDamage,creditDefeat=C.damageActor,C.enemyHitDamage,C.creditDefeat
 local P=${lua(D)}
 local function character(s,i) return P.characters[i==1 and 'traveler' or (s.companion or 'amber')] or P.characters.traveler end
 C.playerBaseHp=P.baseHp
 function C.playerHpFactor(s,i) return character(s,i)[1] end
 function C.playerDefense(s,a) return character(s,a.id)[2] end
 function C.shieldCap(a) return a.maxhp*P.shieldCap end`],
    [`   local scale=C.tableDamageScale(s,source)
   if scale~=1 then`, `   local scale=C.tableDamageScale(s,source)*(100+P.tableDef)/(100+C.playerDefense(s,a))
   if scale~=1 then`],
    // artifacts: max HP
    [`a.maxhp=math.floor((140+hp)*(1+ax/100))`,
     `a.maxhp=math.floor(((C.playerBaseHp or 140)+hp)*(1+ax/100)*(C.playerHpFactor and C.playerHpFactor(s,i) or 1))`],
    // SK06 rock wall, SK20 water shield
    [`local hp=math.max(1,math.floor(a.atk*1.6))`,
     `local hp=math.max(1,math.floor(math.min(a.atk*1.6,C.shieldCap and C.shieldCap(a) or math.huge)))`],
    [`local hp=math.max(1,math.floor(a.atk*1.4))`,
     `local hp=math.max(1,math.floor(math.min(a.atk*1.4,C.shieldCap and C.shieldCap(a) or math.huge)))`],
  ]);
  // weapons: owned from the unlock level; companion-only weapons are not for the traveler
  edit('MapleLogic014', [
    [`local function t(s,item)
if not item then return false end
if not item.quest then return true end`, `local function t(s,item)
if not item then return false end
if item.unlockLevel then return(s.progression and s.progression.level or 1)>=item.unlockLevel end
if not item.quest then return true end`],
    [`return item and n.types[b]==item.type and(not item.bound or item.bound==b)`,
     `return item and n.types[b]==item.type and(not item.bound or item.bound==b)and not(item.companionOnly and b=='traveler')`],
  ]);
  return out;
}
