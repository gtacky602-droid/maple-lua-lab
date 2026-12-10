import assert from 'node:assert/strict';

export function installRaidenArmReach(source, canonical) {
  const start = ' local function drawArmReach(';
  const end = ' function controller.observe(';
  const observe = 'function z.observe(f,s,w,spec,bl,al)';
  const edge = 'aB(W.b.lo,W.b.y-4,W.b.hi-W.b.lo,c.t>=W.at and O or P)';
  for (const [text, anchor] of [[canonical,start],[canonical,end],[source,observe],[source,edge]]) {
    assert.equal(text.split(anchor).length,2,'Unexpected Raiden anchor: '+anchor);
  }
  assert(!source.includes(start),'Arm reach is already installed');
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
  return source.replace(observe,()=>helper+observe)
               .replace(edge,()=> 'drawArmReach(f,s,c,W.b,W.at)\n'+edge);
}
