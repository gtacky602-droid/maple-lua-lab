import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

// R558: save capacity. The native archive keeps its storage and transport (9 records of
// 500 CJK characters, 14 bits each: 7,875 bytes; see checkpoint-server.mjs and
// checkpoint-text.lua). What changes is the checkpoint codec inside MapleView:
//
//  - Format 2 (MPS\3 stored, MPS\4 compressed) names content ids (story nodes, quests,
//    bosses, ...) by their index in a fixed, append-only word list, and writes a set of
//    words (a table whose values are all true, e.g. story.visited) as ascending index steps.
//  - Format 1 saves (MPS\1, MPS\2; every save made before R558) still decode, and the first
//    autosave after the restore rewrites them as format 2.
//
// The widest lab Lv200 saves fall from about 20.9 KB to under 5 KB.

const START = 'local ArchiveCodec=(function()\n';
const END = '\nend)()';

export function codecSource(lab) {
  return fs.readFileSync(path.join(lab, 'native/checkpoint-codec.lua'), 'utf8').replaceAll('\r\n', '\n');
}

export function installSaveCapacity(src, lab) {
  const view = src.get('MapleView');
  assert.equal(view.split(START).length, 2, 'MapleView has one ArchiveCodec block');
  const at = view.indexOf(START) + START.length;
  const end = view.indexOf(END, at);
  assert(end > at);
  const old = view.slice(at, end);
  assert(old.includes("local compressedMagic='MPS\\2'") && !old.includes('wordsMagic'), 'expected the format-1 codec');
  const codec = codecSource(lab);
  assert(codec.includes("local compressedWordsMagic='MPS\\4'") && !codec.includes('@WORDS@'));
  // The archive transport stays as verified in the game since R402.
  assert.equal(view.split('{records=9,characters=500}').length, 2);
  return new Map([['MapleView', view.slice(0, at) + codec + view.slice(end)]]);
}
