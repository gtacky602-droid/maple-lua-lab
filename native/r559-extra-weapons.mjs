import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

// R559: two extra traveler swords (user decision 2026-12-12) on top of R557's enemy balance.
//  - SW09 浜供えの守り剣: reward of nod-bonemos-offerings (Nod-Krai, Lv125).
//  - SW10 向かい風の旗剣: reward of windward-flags (Dornman Port, Lv168).
//  - SW07 base ATK 60,000 -> 37,000 (the option-B fit with the extra swords).
// One edit in MapleInit007, on the line that installs the weapons module, so that the items exist
// before the module builds its id/reward tables (ownership, reward notice, bag rows, equip and
// town upgrade all read those tables). It does not depend on R557's table module beyond the
// optional C.tableBalance flag, so it applies to R557 and to a later R558 (save capacity) alike.
// With the table off (MAPLE_TABLE_OFF) the swords use the lab's default-mode ATK (60 / 600) and
// SW07 keeps its value.

export function extraWeapons(lab) {
  const settings = JSON.parse(fs.readFileSync(path.join(lab, 'content/weapon-settings.json'), 'utf8'));
  const growth = JSON.parse(fs.readFileSync(path.join(lab, 'content/balance/player-growth-20261212.json'), 'utf8'));
  const item = id => settings.items.find(x => x.id === id);
  const rows = [['SW09', 'SW06'], ['SW10', 'SW07']].map(([id, after]) => {
    const it = item(id);
    assert(it && it.quest && growth.weapons[id], id);
    return {id, after, name: it.name, type: it.type, quest: it.quest, upgradeMora: it.upgradeMora,
      atk: growth.weapons[id].atk, defaultAtk: it.atk};
  });
  return {rows, sw07: growth.weapons.SW07.atk};
}

const str = s => JSON.stringify(s);

export function installExtraWeapons(src, lab) {
  const {rows, sw07} = extraWeapons(lab);
  const anchor = 'refs[617]=(refs[615])(refs[1],refs[616])';
  const name = 'MapleInit007';
  const text = src.get(name);
  assert.equal(text.split(anchor).length, 2, anchor);
  assert(text.includes('["id"]="SW08"') && !text.includes('["id"]="SW09"'), 'weapon items');
  const lines = rows.map(r =>
    ` add(${str(r.after)},{["id"]=${str(r.id)},["name"]=${str(r.name)},["type"]=${str(r.type)},["atk"]=on and ${r.atk} or ${r.defaultAtk},["upgradeMora"]=${r.upgradeMora},["quest"]=${str(r.quest)}})`);
  const code = `do -- R559 extra swords
 local items,on=refs[616].items,refs[1].tableBalance
 local function add(after,item)
  for i,v in ipairs(items)do if v.id==after then table.insert(items,i+1,item);return end end
  error('R559: '..after)
 end
${lines.join('\n')}
 if on then for _,v in ipairs(items)do if v.id=='SW07' then v.atk=${sw07} end end end
end
`;
  const out = new Map();
  out.set(name, text.replace(anchor, () => code + anchor));
  return out;
}
