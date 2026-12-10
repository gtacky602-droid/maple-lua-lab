import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { installBossSoloCapture } from '../native/boss-solo-capture.mjs';

const [output, parent, sdk, option] = process.argv.slice(2);
assert.ok(output && parent && sdk, 'Usage: node tools/build_boss_capture_qa.mjs OUTPUT PARENT_GIL SCENE_SDK_SRC [--verify-existing]');
assert.ok(!option || option === '--verify-existing');
const root = path.resolve(output);
const lab = path.resolve(import.meta.dirname, '..');
const scene = await import(pathToFileURL(path.resolve(sdk, 'scene-save.mjs')));
const wire = await import(pathToFileURL(path.resolve(sdk, 'scene/wire.mjs')));
const stage = 'R498_BOSS_SOLO_CAPTURE_QA';
const read = file => fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const baseline = fs.readFileSync(parent);
const receipt = JSON.parse(read(path.join(path.dirname(parent), 'evidence/MAPLE_R498-build.json')));
assert.equal(receipt.stage, 'MAPLE_R498');
assert.equal(sha(baseline), receipt.sha256);
const scripts = file => scene.listClientScripts({mapPath:file, includeSource:true}).scripts;
const before = scripts(parent);
const view = before.find(row => row.name === 'MapleView');
const source = installBossSoloCapture(view.source.replaceAll('\r\n','\n'),
  read(path.join(root,'work/cases.lua')), read(path.join(lab,'native/boss-solo-capture.lua')));
const target = path.join(root,stage+'.gil');
const evidence = path.join(root,'evidence',stage+'-build.json');
if (!option) {
  assert.ok(!fs.existsSync(target) && !fs.existsSync(evidence), 'A capture stage already exists in this output directory');
  fs.mkdirSync(path.dirname(evidence), {recursive:true});
  const changed = scene.setClientScript({mapPath:parent,name:'MapleView',source,outputName:stage+'-MapleView'},path.join(root,'work'));
  assert.ok(changed.replaced && changed.scriptId===view.scriptId);
  const raw = fs.readFileSync(changed.mapPath);
  fs.writeFileSync(target,wire.wrap(raw,wire.replace(wire.container(raw),2,2,Buffer.from(stage))),{flag:'wx'});
}
const bytes = fs.readFileSync(target);
const stable = pack => wire.fields(wire.container(pack)).filter(field => field.id!==2 && field.id!==50);
assert.deepEqual(stable(bytes),stable(baseline));
assert.equal(wire.one(wire.container(bytes),2).toString(),stage);
assert.equal(scene.getLevelSettings({mapPath:target}).loadTier,'high');
const errors = file => scene.checkClientScripts({mapPath:file}).problems.filter(p=>p.severity==='error');
assert.deepEqual(errors(target),errors(parent));
const after = scripts(target);
assert.equal(after.length,57);
const readback = path.join(root,'work',stage,'work/readback');
if (!option) fs.mkdirSync(readback,{recursive:true});
const scriptHashes = {};
for (const [i,row] of after.entries()) {
  assert.equal(row.name,before[i].name);
  assert.equal(row.scriptId,before[i].scriptId);
  assert.equal(row.source,row.name==='MapleView'?source:before[i].source);
  const file=path.join(readback,row.name+'.lua');
  if (option) assert.equal(fs.readFileSync(file,'utf8'),row.source);
  else fs.writeFileSync(file,row.source);
  scriptHashes[row.name]=sha(Buffer.from(row.source));
}
if (option) {
  const recorded=JSON.parse(read(evidence));
  assert.equal(recorded.sha256,sha(bytes));
  assert.deepEqual(recorded.scriptHashes,scriptHashes);
} else {
  const sourceCommit=execFileSync('git',['rev-parse','HEAD'],{cwd:lab,encoding:'utf8'}).trim();
  const result={stage,loadTier:'high',sha256:sha(bytes),baseStage:receipt.stage,baseSha256:receipt.sha256,
    sourceCommit,readbackScripts:after.length,changedScripts:['MapleView'],scriptHashes};
  fs.writeFileSync(evidence,JSON.stringify(result,null,2)+'\n',{flag:'wx'});
}
console.log(stage,sha(bytes),after.length,'high');
