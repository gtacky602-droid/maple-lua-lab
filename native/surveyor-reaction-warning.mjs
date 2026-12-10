import assert from 'node:assert/strict';

export function installSurveyorReactionWarning(source, bossDefinitions) {
  const boss = bossDefinitions.weeklyBosses.find(entry => entry.controller === 'surveyor');
  const move = boss?.moves.find(entry => entry.id === 'TS01');
  assert.deepEqual([move?.warning, move?.recover, move?.total], [60, 72, 136]);

  const makeCast = ' local function makeCast(state,slot,spec,move)\n';
  const oldStripe = '   stripe(cross,50,54,66)';
  assert.equal(source.split(makeCast).length, 2, 'Expected one packed surveyor cast');
  assert.equal(source.split(oldStripe).length, 2, 'Expected the original TS01 stripe');

  // The stage snapshot still embeds the original weekly encounter data.
  const timing = `  if move.id=='TS01' then
   assert(move.warning==54 and move.recover==66 and move.total==130)
   local revised={}
   for key,value in pairs(move) do revised[key]=value end
   revised.warning,revised.recover,revised.total=${move.warning},${move.recover},${move.total}
   move=revised
  end
`;
  return source.replace(makeCast, () => makeCast + timing)
    .replace(oldStripe, '   stripe(cross,50,move.warning,move.recover)');
}
