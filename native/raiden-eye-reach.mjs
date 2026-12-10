import assert from 'node:assert/strict';

export function installRaidenEyeReach(source, canonical) {
  const helper=' local function drawEyeReach(';
  const end=' function controller.observe(';
  const observe='function z.observe(f,s,w,spec,bl,al)';
  const eye="b.targets[#b.targets+1]={kind='eye',x=G.x,charges=G.charges}";
  for(const [text,needle] of [[canonical,helper],[canonical,end],[source,observe],[source,eye]]) {
    assert.equal(text.split(needle).length,2,'Unexpected Raiden anchor: '+needle);
  }
  assert(!source.includes(helper));
  const body=canonical.slice(canonical.indexOf(helper),canonical.indexOf(end));
  return source.replace(observe,()=>body+observe)
    .replace(eye,()=>eye+'\ndrawEyeReach(f,s,c,G.x,y)');
}
