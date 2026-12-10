import assert from 'node:assert/strict';

export function installHereticIceWallWarning(scripts, definitions) {
  const boss=definitions.weeklyBosses.find(entry=>entry.controller==='heretic');
  const card=boss.moves.WH07;
  assert.deepEqual([card.wallWarningStart,card.total,card.locks,card.windows,card.recovery],[83,360,[60],[[144,240]],288]);
  const name='MapleLogic012';
  const old="if key=='WH07'then ab=90 end";
  assert.equal(scripts.get(name).split(old).length,2);
  scripts.set(name,scripts.get(name).replace(old,"if key=='WH07'then ab=c.move.wallWarningStart or 90 end"));
  const init='MapleInit006';
  const anchor='refs[547]=readTable(refs.packedTable547)';
  assert.equal(scripts.get(init).split(anchor).length,2);
  scripts.set(init,scripts.get(init).replace(anchor,()=>anchor+
    "\nfor _,boss in ipairs(refs[547]) do if boss.controller=='heretic' then local c=boss.moves.WH07;assert(c.wallWarningStart==nil and c.windows[1][1]==144 and c.windows[1][2]==240);c.wallWarningStart="+card.wallWarningStart+" end end"));
  return [name,init];
}
