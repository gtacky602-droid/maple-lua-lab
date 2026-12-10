import assert from 'node:assert/strict';

export function installRaidenPostWave(source, canonical) {
  const helper=' local function drawWaveReach(';
  const end=' function controller.observe(';
  const observe='function z.observe(f,s,w,spec,bl,al)';
  const loop='for _,p in ipairs(c.waves)do\n    local function stroke';
  const gate='local aQ=aP>=0 and aP<=36 or bp>=0 and bp<=36';
  for(const [text,anchor] of [[source,observe],[source,loop],[source,gate],[canonical,helper],[canonical,end],
      [canonical,'pulse>=0 and pulse<=60 or last>=0 and last<=60']]) {
    assert.equal(text.split(anchor).length,2,'Unexpected Raiden wave anchor: '+anchor);
  }
  assert(!source.includes(helper));
  const body=canonical.slice(canonical.indexOf(helper),canonical.indexOf(end));
  return source.replace(observe,()=>body+observe)
    .replace(loop,()=>loop.replace('    local function stroke','drawWaveReach(f,s,p,y)\n    local function stroke'))
    .replace(gate,gate.replaceAll('36','60'));
}
