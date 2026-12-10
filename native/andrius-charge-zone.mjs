import assert from 'node:assert/strict';

export function installAndriusCharge(source, canonical) {
  const begin=canonical.indexOf(' -- Charge path shared');
  const end=canonical.indexOf(' local function start(',begin);
  assert(begin>=0 && end>begin);
  const edits=[
    ['function O.spawn(s,w,spec)',canonical.slice(begin,end)+'function O.spawn(s,w,spec)'],
    ['U(w,N(c.origin,c.finish,(t-84)/24),spec.floorY)','U(w,chargeX(c,t),spec.floorY)'],
    ['v(s,w,c.seen[1],c.lastX or c.origin,e.x,442,38,m.damage);c.lastX=e.x',
     'c.dashFrom,c.dashTo=c.lastX or c.origin,e.x\nv(s,w,c.seen[1],c.dashFrom,c.dashTo,442,38,m.damage);c.lastX=e.x'],
    ['drawSpinZone(j,c,spec.floorY,s.camera,X)','drawChargeZone(j,c,s.camera,X)\ndrawSpinZone(j,c,spec.floorY,s.camera,X)'],
    ['local aa=({swipe=72,tail=84,leap=120,dash=108})[m]','local aa=({swipe=72,tail=84,leap=120})[m]']
  ];
  for(const [old,updated] of edits){
    assert.equal(source.split(old).length,2,old);
    source=source.replace(old,()=>updated);
  }
  return source;
}
