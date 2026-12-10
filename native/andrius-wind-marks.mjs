import assert from 'node:assert/strict';

export function installAndriusWindMarks(source,canonical) {
  const rows=canonical.match(/ -- Sheet 11 floor marks begin[\s\S]*? -- Sheet 11 floor marks end/);
  assert.ok(rows);
  const observe='function O.observe(f,s,w,spec,aA,Y)';
  const cue="if m=='roar' and t<180 then";
  for(const anchor of [observe,cue]) assert.equal(source.split(anchor).length,2);
  return source.replace(observe,rows[0]+'\n'+observe)
    .replace(cue,"if m=='roar' then drawRoarMarks(j,c,t,spec.floorY,X) end\n"+cue);
}
