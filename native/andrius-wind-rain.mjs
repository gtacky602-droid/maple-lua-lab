import assert from 'node:assert/strict';

export function installAndriusWindRain(source, spawnData) {
  const anchor = '  spec.moves.WA05.lock=24';
  assert.equal(source.split(anchor).length, 2);
  const moves = spawnData.find(row => row.controller === 'andrius').moves;
  assert.deepEqual([moves.WA08.lock, moves.WA09.lock], [26, 72]);
  const lines = ['WA08'].map(id => '  spec.moves.' + id + '.lock=' + moves[id].lock);
  assert.ok(lines.every(line => !source.includes(line)));
  const drawAnchor = "if m=='wave'and c.startX then";
  assert.equal(source.split(drawAnchor).length, 2);
  const cue = [
    "if m=='rain' and t>=71 and t<132 then",
    " for _,dx in ipairs({-14,0,14}) do",
    "  X(j,c.origin+dx-4,250,9,7,T)",
    "  X(j,c.origin+dx-1,257,3,6,T)",
    " end",
    "end",
  ].join('\n');
  return source.replace(anchor, [anchor, ...lines].join('\n')).replace(drawAnchor, cue+'\n'+drawAnchor);
}
