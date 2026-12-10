import assert from 'node:assert/strict';

export function installShoukiImpactMarks(source,canonical) {
  const block=canonical.match(/ -- Impact marks data start[\s\S]+? -- Impact marks renderer end/);
  assert.ok(block);
  const observe='function E.observe(f,s,w,spec,bG,bd)';
  const anchor='b.warnings={}\nfor _,aD in ipairs(az(spec,c,w))do';
  for(const term of [observe,anchor]) assert.equal(source.split(term).length,2);
  return source.replace(observe,block[0]+'\n'+observe)
    .replace(anchor,'drawImpactMarks(w,c,spec,am,G)\n'+anchor);
}
