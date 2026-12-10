import assert from 'node:assert/strict';

// Update only a cast-local copy of the two legacy weekly data cards.
export function installSurveyorPendulumWarning(source, definitions) {
  const moves = definitions.weeklyBosses.find(boss => boss.controller === 'surveyor').moves;
  const anchor = " local function makeCast(state,slot,spec,move)\n";
  assert.equal(source.split(anchor).length, 2);
  const branches = [];
  for (const [key, recover, total, expected] of [['TS04',62,134,87],['TS05',120,190,89]]) {
    const move = moves[key];
    const shift = expected - 48;
    assert.deepEqual([move.warning,move.recover,move.total], [expected,recover+shift,total+shift]);
    branches.push(`  if move.id=='${key}' then
   assert(move.warning==48 and move.recover==${recover} and move.total==${total})
   local card={}
   for key,value in pairs(move) do card[key]=value end
   card.warning,card.recover,card.total=${move.warning},${move.recover},${move.total}
   move=card
  end
`);
  }
  let next = source.replace(anchor, () => anchor + branches.join(''));
  for (const [before,after] of [
    ['front(176,400,48,62)','front(176,400,move.warning,move.recover)'],
    ['front(195,405,48,58)','front(195,405,move.warning,move.warning+10)'],
    ['add(origin-110,origin+110,430,480,108,120)','add(origin-110,origin+110,430,480,move.recover-12,move.recover)'],
  ]) {
    assert.equal(next.split(before).length, 2);
    next = next.replace(before,after);
  }
  return next;
}
