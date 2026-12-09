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

export function installQuarryKeeperLanterns(source, canonical) {
  const start = ' local quarryKeeperLantern=';
  const draw = 'function C.drawEnemyIdleArt(';
  const anchor = " if e.spawnId=='mond-watchtower-1' then drawWatchtowerShield(f,s,e) end";
  const call = " if e.spawnId=='liyue-quarry-storage-keeper' then drawQuarryKeeperLanterns(f,s,e) end";
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const lua = source.replaceAll('\r\n', '\n');
  const reference = canonical.replaceAll('\r\n', '\n');
  assert.equal(reference.split(start).length, 2, 'Unexpected quarry keeper lantern source');
  const art = start + reference.split(start)[1].split(draw)[0].trimEnd();
  assert.equal(lua.split(draw).length, 2, 'Unexpected packed enemy draw function');
  assert.equal(lua.split(anchor).length, 2, 'Missing packed watchtower shield');
  assert(!lua.includes(start), 'Quarry keeper lanterns are already installed');
  return lua.replace(draw, () => art + '\n' + draw)
    .replace(anchor, () => anchor + '\n' + call)
    .replaceAll('\n', newline);
}

export function installCanopyFungusMotes(source, canonical) {
  const start = ' local canopyMotes=';
  const canonicalFrame = ' function C.frame(s,mode,profile)';
  const packedFrame = 'function C.frame(s,bE,aX)';
  const draw = 'b.draw(aZ,s,h,c,cast,bE,aX)';
  const call = "if c.id=='original-canopy-fungus' then drawCanopyMotes(aZ,s,h) end";
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const lua = source.replaceAll('\r\n', '\n');
  const reference = canonical.replaceAll('\r\n', '\n');
  assert.equal(reference.split(start).length, 2, 'Unexpected canopy motes source');
  assert.equal(lua.split(packedFrame).length, 2, 'Unexpected packed field frame');
  assert.equal(lua.split(draw).length, 2, 'Unexpected packed field boss draw call');
  assert(!lua.includes(start), 'Canopy fungus motes are already installed');
  const art = start + reference.split(start)[1].split(canonicalFrame)[0].trimEnd();
  return lua.replace(packedFrame, () => art + '\n' + packedFrame)
    .replace(draw, () => draw + '\n' + call)
    .replaceAll('\n', newline);
}
