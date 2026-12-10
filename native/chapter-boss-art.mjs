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

export function installQuarryKeeperSheet(source, canonical) {
  const draw='function C.drawEnemyIdleArt(f,s,e,d,c)';
  const old=" if e.spawnId=='liyue-quarry-storage-keeper' then drawQuarryKeeperLanterns(f,s,e) end";
  const previous=' local quarryKeeperLantern=';
  const start=' local quarryKeeperLights=';
  const reference=' function C.drawEnemyIdleArt';
  const lua=source.replaceAll('\r\n','\n');
  assert.equal(lua.split(draw).length,2);
  assert.equal(lua.split(previous).length,2);
  assert.equal(lua.split(old).length,2);
  assert.equal(canonical.split(start).length,2);
  const art=start+canonical.split(start)[1].split(reference)[0];
  const head=lua.slice(0,lua.indexOf(previous));
  const tail=lua.slice(lua.indexOf(draw)+draw.length);
  return head+art+draw+"\n if e.spawnId=='liyue-quarry-storage-keeper' then return drawQuarryKeeperSheet(f,s,e,c) end"
    +tail.replace(old+'\n','');
}

export function installWatchtowerSheet(source, canonical) {
  const draw='function C.drawEnemyIdleArt(f,s,e,d,c)';
  const old=" if e.spawnId=='mond-watchtower-1' then drawWatchtowerShield(f,s,e) end";
  const previous=' local watchtowerShield=';
  const start=' local function watchtowerPose(';
  const next=' local quarryKeeperLights=';
  const lua=source.replaceAll('\r\n','\n');
  assert.equal(lua.split(draw).length,2);
  assert.equal(lua.split(previous).length,2);
  assert.equal(lua.split(old).length,2);
  assert.equal(canonical.split(start).length,2);
  const art=start+canonical.split(start)[1].split(next)[0];
  const trimmed=lua.slice(0,lua.indexOf(previous))+art+lua.slice(lua.indexOf(next,lua.indexOf(previous)));
  return trimmed.replace(draw, draw+"\n if e.spawnId=='mond-watchtower-1' then return drawWatchtowerSheet(f,s,e,c) end")
    .replace(old+'\n','');
}
