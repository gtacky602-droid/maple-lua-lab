import assert from 'node:assert/strict';

export function installPrimalSwordDropWings(source,canonical){
 const start=' -- WG02 raises the orange fan',end=" -- WG01's four violet orbs";
 assert.equal(canonical.split(start).length,2);
 const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
 assert(helper.includes('local function swordDropWing(c,side)') && !source.includes(start));
 function once(from,to){
  assert.equal(source.split(from).length,2,'Expected one '+from);
  source=source.replace(from,()=>to);
 }
 once(end,helper+end);
 const orb="if c and c.key=='WG01' then spread,bank=fourOrbWing(c,side) end";
 once(orb,orb.slice(0,-4)+" elseif c and c.key=='WG02' then spread,bank=swordDropWing(c,side) end");
 once("if c and c.key=='WG01' and bQ~='rect' then","if c and (c.key=='WG01' or c.key=='WG02') and bQ~='rect' then");
 return source;
}
