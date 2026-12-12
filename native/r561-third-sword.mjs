import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

// R561: the third extra traveler sword (plan A, user decision 2026-12-12), on top of R558 + R559.
//  - SW11 水洞の調圧剣: reward of fon-hidden-lab-access (Fontaine, Lv94), placed after SW05.
//  - SW05 base ATK 1,900 -> 1,700 (Lv80 inside the table +-30%).
//  - Save format 2: 'SW11' appended to the append-only word list in MapleView's checkpoint codec,
//    as in the lab's native/checkpoint-codec.lua; no existing index moves.
// Two edits: MapleInit007 (before the weapons installer line, after R559's block) and MapleView
// (end of the word list). With the table off (MAPLE_TABLE_OFF) SW11 uses the lab default-mode ATK
// and SW05 keeps its value.

export function thirdSword(lab) {
  const settings = JSON.parse(fs.readFileSync(path.join(lab, 'content/weapon-settings.json'), 'utf8'));
  const growth = JSON.parse(fs.readFileSync(path.join(lab, 'content/balance/player-growth-20261212.json'), 'utf8'));
  const it = settings.items.find(x => x.id === 'SW11');
  assert(it && it.quest && growth.weapons.SW11);
  const codec = fs.readFileSync(path.join(lab, 'native/checkpoint-codec.lua'), 'utf8').replaceAll('\r\n', '\n');
  assert(codec.includes('\n!one\n SW11\n]==]'), 'lab word list ends with SW11');
  return {id: 'SW11', after: 'SW05', name: it.name, type: it.type, quest: it.quest, upgradeMora: it.upgradeMora,
    atk: growth.weapons.SW11.atk, defaultAtk: it.atk, sw05: growth.weapons.SW05.atk};
}

const str = s => JSON.stringify(s);

export function installThirdSword(src, lab) {
  const w = thirdSword(lab);
  const out = new Map();
  // Weapons
  const anchor = 'refs[617]=(refs[615])(refs[1],refs[616])';
  const init = src.get('MapleInit007');
  assert.equal(init.split(anchor).length, 2, anchor);
  assert(init.includes('do -- R559 extra swords') && !init.includes('["id"]="SW11"'), 'R559 applied, R561 not yet');
  const code = `do -- R561 third sword
 local items,on=refs[616].items,refs[1].tableBalance
 local placed
 for i,v in ipairs(items)do if v.id==${str(w.after)} then
  table.insert(items,i+1,{["id"]=${str(w.id)},["name"]=${str(w.name)},["type"]=${str(w.type)},["atk"]=on and ${w.atk} or ${w.defaultAtk},["upgradeMora"]=${w.upgradeMora},["quest"]=${str(w.quest)}})
  if on then v.atk=${w.sw05} end
  placed=true;break
 end end
 assert(placed,'R561: ${w.after}')
end
`;
  out.set('MapleInit007', init.replace(anchor, () => code + anchor));
  // Save word list (format 2, append-only)
  const view = src.get('MapleView');
  const tail = '\n!one\n]==]\nlocal words,wordIndex={},{}';
  assert.equal(view.split(tail).length, 2, 'MapleView word list tail');
  out.set('MapleView', view.replace(tail, () => '\n!one\n SW11\n]==]\nlocal words,wordIndex={},{}'));
  return out;
}
