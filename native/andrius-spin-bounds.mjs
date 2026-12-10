import assert from 'node:assert/strict';

export function installAndriusSpin(source, canonical) {
  const helpers=canonical.slice(canonical.indexOf(' -- Spin warning and contact share'), canonical.indexOf(' local function start('));
  assert(helpers.includes('local function drawSpinZone('));
  const hook='function O.spawn(s,w,spec)';
  const oldBounds='c.left,c.right=c.origin-(c.dir>0 and 114.4 or 176),c.origin+(c.dir>0 and 176 or 114.4)';
  const range='local aa=({swipe=72,tail=84,spin=108,leap=120,dash=108})[m]';
  for(const marker of [hook,oldBounds,range]) assert.equal(source.split(marker).length,2,marker);
  return source.replace(hook,helpers+hook)
    .replace(oldBounds,'c.left,c.right=spinBounds(c)')
    .replace(range,"drawSpinZone(j,c,spec.floorY,s.camera,X)\n"+range.replace('spin=108,',''));
}
