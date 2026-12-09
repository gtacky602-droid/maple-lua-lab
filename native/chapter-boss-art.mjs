import assert from 'node:assert/strict';

export function installWatchtowerShield(source, canonical) {
  const start = ' local watchtowerShield=';
  const next = 'function C.drawEnemyIdleArt(';
  assert.equal(canonical.split(start).length, 2, 'Unexpected watchtower shield source');
  const art = start + canonical.split(start)[1].split(next)[0].trimEnd();
  const sourceStart = 'function C.drawEnemyIdleArt(f,s,e,d,c)';
  const sourceEnd = '\nend\nfunction C.drawDanukiArt(';
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  let patched = source.replaceAll('\r\n', '\n');
  assert.equal(patched.split(sourceStart).length, 2, 'Unexpected packed enemy draw function');
  const [before, after] = patched.split(sourceStart);
  assert(after.includes(sourceEnd), 'Missing packed enemy draw terminator');
  const drawEnd = after.indexOf(sourceEnd);
  const shield = " if e.spawnId=='mond-watchtower-1' then drawWatchtowerShield(f,s,e) end";
  patched = before + art + '\n' + sourceStart + after.slice(0, drawEnd) + '\n' + shield + after.slice(drawEnd);
  return patched.replaceAll('\n', newline);
}
