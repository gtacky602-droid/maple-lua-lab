import assert from 'node:assert/strict';

export function installBeidouGuardBranchArt(packed,canonical) {
  const start=' local function guardBranchArt(';
  const end=' function D.observe(f,s,run,spec,mode,profile)';
  const observe='function D.observe(f,s,d,c,aJ,ag)';
  const compose='table.move(f.draws,1,#f.draws,#Z.draws+1,Z.draws);f.draws=Z.draws';
  for (const [text,anchor] of [[canonical,start],[canonical,end],[packed,observe],[packed,compose]]) {
    assert.equal(text.split(anchor).length,2,'Missing or repeated Beidou anchor: '+anchor);
  }
  const art=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
  return packed.replace(observe,art+observe).replace(compose,'guardBranchArt(v,b,n)\n'+compose);
}

