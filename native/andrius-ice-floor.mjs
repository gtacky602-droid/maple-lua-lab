import assert from 'node:assert/strict';

// The native stage's weekly encounter table is decoded before controller registration.
export function installAndriusIceFloor(source, spawnData) {
  const anchor = 'modules["weekly-andrius"]=function()';
  assert.equal(source.split(anchor).length, 2);
  const wolf = spawnData.find(row => row.controller === 'andrius');
  const ids = ['WA04', 'WA05'];
  assert.deepEqual(ids.map(id => wolf.moves[id].lock), [24,24]);
  const changes = ids.map(id => '  spec.moves.' + id + '.lock=' + wolf.moves[id].lock).join('\n');
  const before = "do\n for _,spec in pairs(ctx.refs[547]) do\n  if spec.controller=='andrius' then\n";
  const after = "\n  end\n end\nend\n";
  assert.ok(!source.includes(before));
  return source.replace(anchor, before + changes + after + anchor);
}
