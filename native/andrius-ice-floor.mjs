import assert from 'node:assert/strict';

// Apply the same data when native registration supplies the decoded encounter table.
export function installAndriusIceFloor(source, spawnData) {
  const anchor = "function O.spawn(s,w,spec)\nw.stage,w.pose,w.index,w.notice='P1','ready',1,spec.noticeTicks";
  assert.equal(source.split(anchor).length, 2);
  const wolf = spawnData.find(row => row.controller === 'andrius');
  const ids = ['WA04', 'WA05'];
  assert.deepEqual(ids.map(id => wolf.moves[id].lock), [24,24]);
  const changes = ids.map(id => '  spec.moves.' + id + '.lock=' + wolf.moves[id].lock).join('\n');
  assert.ok(!source.includes(changes));
  return source.replace(anchor, anchor.replace('\n', '\n' + changes + '\n'));
}
