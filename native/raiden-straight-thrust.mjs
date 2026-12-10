import assert from 'node:assert/strict';

export function installRaidenThrust(source, canonical) {
  const tables = ' local thrustParts={';
  const reach = ' local function drawArmReach(';
  const next = ' local function drawEyeReach(';
  for (const marker of [tables, reach, next]) assert.equal(canonical.split(marker).length, 2);
  for (const marker of [reach, next]) assert.equal(source.split(marker).length, 2);
  assert(!source.includes(tables));
  const oldStart = source.indexOf(reach);
  const oldEnd = source.indexOf(next, oldStart);
  const oldArm = source.slice(oldStart, oldEnd);
  const start = canonical.indexOf(tables);
  const newArm = canonical.slice(canonical.indexOf(reach), canonical.indexOf(next));
  const branch = "  if c.key=='WR11' then\n   drawStraightThrust(paint,c,at,left,right,top,bottom)\n   return\n  end\n";
  // Require all surrounding packed code to match before installing a visual-only branch.
  assert.equal(newArm.replace(branch,'').replace('local rise=.24+', "local rise=c.key=='WR11' and .50 or .24+"), oldArm);
  return source.slice(0,oldStart) + canonical.slice(start,canonical.indexOf(next)) + source.slice(oldEnd);
}
