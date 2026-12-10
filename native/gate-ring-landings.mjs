import assert from 'node:assert/strict';

export function installGateRingLandings(source, wt13Locks) {
  assert.deepEqual(wt13Locks, [41]);
  function replaceOnce(before, after) {
    assert.equal(source.split(before).length, 2, 'unexpected gate ring module layout');
    source = source.replace(before, after);
  }
  const original = "if key=='WT01' then c.move=setmetatable({locks={12,72,140}},{__index=c.move}) end";
  replaceOnce(original, original+"\nif key=='WT13' then c.move=setmetatable({locks={"+wt13Locks.join(',')+"}},{__index=c.move}) end");
  const check='if (c.key~="WT01" or c.points[i]) and c.t>=math.max(0,H[1]-74)and c.t<H[2] then';
  replaceOnce(check, "local cue=math.max(0,H[1]-74)\nif c.key=='WT08' or c.key=='WT13' or c.key=='WT15' then cue=math.max(cue,c.move.locks[1]) end\n"+check.replace('math.max(0,H[1]-74)and','cue and'));
  const marker='for index=1,#v.warnings do\nlocal z=v.warnings[c.key==\'WT01\' and #v.warnings-index+1 or index]';
  replaceOnce(marker, "local framed=c.key=='WT01' or c.key=='WT08' or c.key=='WT13' or c.key=='WT15'\nfor index=1,#v.warnings do\nlocal z=v.warnings[framed and #v.warnings-index+1 or index]");
  replaceOnce("if c.key=='WT01' then\n     local left,right=", "if framed then\n     local left,right=");
  return source;
}
