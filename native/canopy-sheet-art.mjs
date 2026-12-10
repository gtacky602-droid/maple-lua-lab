import assert from 'node:assert/strict';

const alphabet85 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~';

function nativeBytes(raw) {
  // The stage codec uses a leading tilde and reads a complete group of five digits.
  const bytes = Buffer.alloc(Math.ceil(raw.length / 4) * 4);
  raw.copy(bytes);
  let text = '~';
  for (let i = 0; i < bytes.length; i += 4) {
    let value = bytes.readUInt32BE(i);
    const group = Array(5);
    for (let j = 4; j >= 0; j--) {
      group[j] = alphabet85[value % 85];
      value = Math.floor(value / 85);
    }
    text += group.join('');
  }
  return text;
}

function replaceOnce(source, anchor, output) {
  assert.equal(source.split(anchor).length, 2, 'Expected exactly one Lua anchor: '+anchor);
  return source.replace(anchor, () => output);
}

export function installCanopySheetProfiles(source, art) {
  const definitions = ['local canopySheetArt={}'];
  let id = -42000;
  for (const [pose, entry] of Object.entries(art.poses)) {
    assert.match(pose, /^[A-Za-z]+$/);
    const profiles = [];
    for (const [profile, row] of Object.entries(entry.profile)) {
      assert.match(profile, /^(legacy|h48c32|h32c16)$/);
      id--;
      const encoded = nativeBytes(Buffer.from(row.data, 'base64'));
      definitions.push(`assert(profiles[${id}]==nil)`);
      definitions.push(`profiles[${id}]={${row.width},${row.height},${row.colors},"${encoded}"}`);
      profiles.push(`${profile}=${id}`);
    }
    definitions.push(`canopySheetArt.${pose}=makeArt({anchorX=${entry.anchorX},box={${entry.box.join(',')}}},{${profiles.join(',')}})`);
  }
  definitions.push('ctx.canopySheetArt=canopySheetArt');
  const at = source.lastIndexOf('\nend');
  assert(at > 0 && /^\s*end\s*$/.test(source.slice(at)));
  return source.slice(0,at)+'\n'+definitions.join('\n')+source.slice(at);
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
