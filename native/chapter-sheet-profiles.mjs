import assert from 'node:assert/strict';

const alphabet85 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz!#$%&()*+-;<=>?@^_`{|}~';

export function nativeBytes(raw) {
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

export function installChapterSheetProfiles(source, art, name, firstId) {
  assert.match(name, /^[a-z][A-Za-z]+SheetArt$/);
  const definitions = [`local ${name}={}`];
  let id = firstId;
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
    definitions.push(`${name}.${pose}=makeArt({anchorX=${entry.anchorX},box={${entry.box.join(',')}}},{${profiles.join(',')}})`);
  }
  definitions.push(`ctx.${name}=${name}`);
  const at = source.lastIndexOf('\nend');
  assert(at > 0 && /^\s*end\s*$/.test(source.slice(at)));
  return source.slice(0,at)+'\n'+definitions.join('\n')+source.slice(at);
}
