import assert from 'node:assert/strict';

export function installSurveyorColumnWarning(source, definitions) {
  const card = definitions.weeklyBosses.find(boss => boss.controller === 'surveyor').moves.TS06;
  assert.deepEqual([card.warning,card.recover,card.total],[83,139,213]);
  const anchor=' local function makeCast(state,slot,spec,move)\n';
  const revised=`  if move.id=='TS06' then
   assert(move.warning==54 and move.recover==110 and move.total==184)
   local copy={}
   for k,v in pairs(move) do copy[k]=v end
   copy.warning,copy.recover,copy.total=${card.warning},${card.recover},${card.total}
   move=copy
  end
`;
  for (const [old,updated] of [
    [anchor,anchor+revised],
    ['stripe(cross-95,42,54,66)','stripe(cross-95,42,move.warning,move.warning+12)'],
    ['stripe(cross+95,42,98,110)','stripe(cross+95,42,move.recover-12,move.recover)'],
  ]) {
    assert.equal(source.split(old).length,2,'Expected exactly one source anchor for TS06');
    source=source.replace(old,()=>updated);
  }
  return source;
}
