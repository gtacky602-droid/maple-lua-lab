import assert from 'node:assert/strict';

// Import the same Lua function as the Web game and leave the old imminent-lane and AI code in place.
export function installAzhdahaSafeLaneCue(before, webSource) {
  const start=webSource.indexOf(' function C.azhdahaSafeLaneCue(c)');
  const end=webSource.indexOf(' function C.aiAvoidTarget(s,a)',start);
  assert(start>=0 && end>start);
  const cue=webSource.slice(start,end);
  assert(cue.includes('ticks<=120') && cue.includes('c.safe[wave]'));
  let result=before;
  for (const [old,revised] of [
    ['function C.aiAvoidTarget(s,a)\nlocal w,spec=C.currentWeeklyBoss(s)\nif w and spec.controller==\'azhdaha\'',
     cue+'function C.aiAvoidTarget(s,a)\nlocal w,spec=C.currentWeeklyBoss(s)\nif w and spec.controller==\'azhdaha\''],
    ['z.safeLane=V(c)\n','z.safeLane=V(c)\nlocal refuge=C.azhdahaSafeLaneCue(c)\nz.safeLaneCue=refuge\n'],
    ["if z.safeLane then\nlocal v=spec.width/3\nlocal au=(z.safeLane-.5)*v\nj(au-48,c.floor-4,96,3,'#7bdabe')\nas(au,c.floor-18,'安全帯','#bcf8dc')",
     "if refuge then\nlocal v=spec.width/3\nlocal au=(refuge.lane-.5)*v\nj(au-48,c.floor-4,96,3,'#7bdabe')\nas(au,c.floor-18,refuge.ticks>0 and '次の安全帯' or '安全帯','#bcf8dc')"],
  ]) {
    assert.equal(result.split(old).length,2,'Expected one packed safe-lane anchor');
    result=result.replace(old,()=>revised);
  }
  return result;
}
