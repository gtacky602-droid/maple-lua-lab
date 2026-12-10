import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir, readFile, writeFile} from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {installBossGeometryVisibility} from '../native/boss-geometry-visibility.mjs';

const [stage, sceneLibrary, out] = process.argv.slice(2);
assert(stage && sceneLibrary && out, 'Expected input.gil scene-save.mjs output-directory');
const scene = await import(pathToFileURL(path.resolve(sceneLibrary)));
const rows = scene.listClientScripts({mapPath:path.resolve(stage), includeSource:true}).scripts;
const scripts = new Map(rows.map(row=>[row.name,row.source]));
const before = new Map(scripts);
const changed = installBossGeometryVisibility(scripts);
assert.throws(()=>installBossGeometryVisibility(scripts), /Expected one packed Lua anchor/);
const hash = bytes=>createHash('sha256').update(bytes).digest('hex');
const report = {stage:path.basename(stage), stageSha256:hash(await readFile(stage)), changes:[]};
await mkdir(path.join(out,'before'),{recursive:true});
for (const [name, source] of scripts) {
  assert.match(name,/^Maple\w+$/);
  if (!changed.includes(name)) {
    assert.equal(source,before.get(name));
    await writeFile(path.join(out,'before',name+'.lua'),source);
    continue;
  }
  report.changes.push({module:name, before:hash(before.get(name)), after:hash(source)});
  for (const [folder, text] of [['before',before.get(name)], ['after',source]]) {
    const dir = path.join(out,folder);
    await mkdir(dir,{recursive:true});
    await writeFile(path.join(dir,name+'.lua'),text);
  }
}
// Prove late anchor failure does not leave the first two scripts patched.
const invalid = new Map(before);
invalid.set('MapleLogic013','broken input');
const untouched = new Map(invalid);
assert.throws(()=>installBossGeometryVisibility(invalid), /Expected one packed Lua anchor/);
assert.deepEqual(invalid,untouched);
await writeFile(path.join(out,'native-sources.json'), JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
