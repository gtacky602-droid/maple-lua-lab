import assert from 'node:assert/strict';

import { installChapterSheetProfiles } from './chapter-sheet-profiles.mjs';

function replaceOnce(source, anchor, output) {
  assert.equal(source.split(anchor).length, 2, 'Expected exactly one Lua anchor: '+anchor);
  return source.replace(anchor, () => output);
}

export function installCanopySheetProfiles(source, art) {
  return installChapterSheetProfiles(source, art, 'canopySheetArt', -42000);
}

export function installCanopySheetReference(source) {
  const anchor = 'refs[401]={["idle"]=art[537]}';
  return replaceOnce(source, anchor, 'refs[1].canopySheetArt=assert(ctx.canopySheetArt)\n'+anchor);
}

export function installCanopySheetGuardian(source, canonical) {
  const begin = ' local canopyMotes=';
  const draw = ' function guardian.draw(f,s,b,spec,cast,mode,profile)';
  assert.equal(canonical.split(begin).length,2);
  const helper = begin+canonical.split(begin)[1].split(draw)[0];
  const anchor = '  C.drawFieldDisplayArt(f,art,x,b.y,spec.artHeight,mode,profile,b.facing>0)';
  const body = canonical.slice(canonical.indexOf("  if spec.controller=='canopyFungus'"),canonical.indexOf('  if b.recovering then rect'));
  assert(body.includes('drawCanopy'));
  return replaceOnce(replaceOnce(source, draw, helper+draw), anchor, body.trimEnd().replace('art.idle or art','art'));
}

export function installCanopySheetFrame(source) {
  const draw = 'b.draw(aZ,s,h,c,cast,bE,aX)';
  return replaceOnce(source, draw, draw+'\nif aZ.chapterBossPose then f.fieldBoss.chapterBossPose=aZ.chapterBossPose end');
}
