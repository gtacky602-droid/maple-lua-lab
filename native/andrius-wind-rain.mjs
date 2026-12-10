import assert from 'node:assert/strict';

export function installAndriusWindRain(source, spawnData) {
  const anchor = '  spec.moves.WA05.lock=24';
  assert.equal(source.split(anchor).length, 2);
  const moves = spawnData.find(row => row.controller === 'andrius').moves;
  assert.deepEqual([moves.WA08.lock, moves.WA09.lock], [26, 71]);
  const lines = ['WA08', 'WA09'].map(id => '  spec.moves.' + id + '.lock=' + moves[id].lock);
  assert.ok(lines.every(line => !source.includes(line)));
  return source.replace(anchor, [anchor, ...lines].join('\n'));
}
