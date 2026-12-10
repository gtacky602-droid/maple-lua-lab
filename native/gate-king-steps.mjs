import assert from 'node:assert/strict';

export function installGateKingSteps(source, canonical, locks) {
  function replaceOnce(old, replacement) {
    assert.equal(source.split(old).length, 2, 'unexpected WT01 module layout');
    source = source.replace(old, replacement);
  }
  assert.deepEqual(locks, [12, 72, 140]);
  const start = "mark=aN(spec,a.x),points={},shots={},seen={}}";
  replaceOnce(start, start+"\nif key=='WT01' then c.move=setmetatable({locks={"+locks.join(',')+"}},{__index=c.move}) end");
  replaceOnce('if c.t>=math.max(0,H[1]-74)and c.t<H[2] then',
              'if (c.key~="WT01" or c.points[i]) and c.t>=math.max(0,H[1]-74)and c.t<H[2] then');
  replaceOnce('v.warnings=M.warnings(w,spec,c)\nfor _,z in ipairs(v.warnings)do',
              "v.warnings=M.warnings(w,spec,c)\nfor index=1,#v.warnings do\nlocal z=v.warnings[c.key=='WT01' and #v.warnings-index+1 or index]");
  const boundary=canonical.split("if c.key=='WT01' then\n     local left,right=")[1];
  assert.ok(boundary);
  const draw = "if c.key=='WT01' then\n     local left,right="+boundary.split('\n    else\n')[0].replaceAll('rect(', 'A(');
  const old='A(z.lo,z.y-2,z.hi-z.lo,3,z.color,ba);A(z.lo,z.y-z.h,2,z.h,z.color,ba);A(z.hi-2,z.y-z.h,2,z.h,z.color,ba)';
  replaceOnce(old,draw+'\nelse\n'+old+'\nend');
  return source;
}
