import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import * as scene from '../../milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/scene-save.mjs';
import * as wire from '../../milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src/scene/wire.mjs';

// MAPLE_R564_MAPTIERS (verification build on MAPLE_R563_ATLAS): three-tier atlas, Mondstadt entrances,
// no level check on ordinary gates.  node build.mjs <lab> <sourceCommit> [parts]
//   parts: comma list of atlas,routes,levels (default all). The packed tables come from work/packed.
const [lab, sourceCommit, partList='atlas,routes,levels'] = process.argv.slice(2);
assert.match(sourceCommit, /^[a-f0-9]{40}$/);
const parts=new Set(partList.split(','));
const root=import.meta.dirname;
const stage=process.env.STAGE||'MAPLE_R564_MAPTIERS';
const CEILING=459148;
const PY='C:/Python314/python.exe';
const baseline=path.join(root,'..','maple-native-r563-dot-atlas-20261214','MAPLE_R563_ATLAS.gil');
const receipt=JSON.parse(fs.readFileSync(path.join(path.dirname(baseline),'evidence/MAPLE_R563_ATLAS-build.json')));
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const original=fs.readFileSync(baseline);
assert.equal(hash(original),receipt.sha256);
const baseScripts=scene.listClientScripts({mapPath:baseline,includeSource:true}).scripts;
const bytes=text=>Buffer.byteLength(text);
const src=new Map(baseScripts.map(s=>[s.name,s.source.replaceAll('\r\n','\n')]));
const before=new Map(src);

const r=await import(pathToFileURL(path.join(lab,'native','r564-atlas-tiers.mjs')));
const packed={graph:fs.readFileSync(path.join(root,'work/packed/graph.txt'),'ascii'),geo:fs.readFileSync(path.join(root,'work/packed/geo.txt'),'ascii')};
const packReport=JSON.parse(fs.readFileSync(path.join(root,'work/packed/pack.json')));
assert(parts.has('atlas') && parts.has('routes'),'the atlas data is built from the patched routes');
for (const [name,text] of r.installTables(src,packed)) src.set(name,text);
src.set('MapleView',r.installAtlasTiers(src.get('MapleView'),lab));
if (parts.has('levels')) src.set('MapleLogic004',r.openGatesByLevel(src.get('MapleLogic004')));

const changed=[...src.keys()].filter(n=>src.get(n)!==before.get(n));
let current=baseline;
for (const name of changed) {
  const after=src.get(name);
  assert(bytes(after)<=CEILING,name+' '+bytes(after));
  const old=baseScripts.find(s=>s.name===name);
  const result=scene.setClientScript({mapPath:current,name,source:after,outputName:stage+'-'+name},path.join(root,'work'));
  assert(result.replaced && result.scriptId===old.scriptId);
  current=result.mapPath;
}
const built=fs.readFileSync(current);
const deliverable=path.join(root,stage+'.gil');
if (process.env.DRY) { const tmp=path.join(root,'work','dry.gil'); fs.writeFileSync(tmp,wire.wrap(built,wire.replace(wire.container(built),2,2,Buffer.from(stage)))); console.log(execFileSync(PY,[path.join(lab,'tools','stage_save_size.py'),tmp]).toString().trim()); console.log(Object.fromEntries(changed.map(n=>[n,[bytes(before.get(n)),bytes(src.get(n))]]))); const rb=path.join(root,'work','dry-readback'); fs.mkdirSync(rb,{recursive:true}); for (const s of scene.listClientScripts({mapPath:tmp,includeSource:true}).scripts) fs.writeFileSync(path.join(rb,s.name+'.lua'),s.source); process.exit(0); }
fs.writeFileSync(deliverable,wire.wrap(built,wire.replace(wire.container(built),2,2,Buffer.from(stage))),{flag:'wx'});
const contents=fs.readFileSync(deliverable);
const stableFields=b=>wire.fields(wire.container(b)).filter(field=>![2,50].includes(field.id));
assert.deepEqual(stableFields(contents),stableFields(original));
assert.deepEqual(fs.readFileSync(baseline),original);
assert.equal(wire.one(wire.container(contents),2).toString(),stage);
assert.equal(scene.getLevelSettings({mapPath:deliverable}).loadTier,'high');
const check=mapPath=>scene.checkClientScripts({mapPath}).problems;
const errors=mapPath=>check(mapPath).filter(p=>p.severity==='error');
assert.deepEqual(errors(deliverable),errors(baseline));
const tally=list=>list.reduce((t,p)=>(t[p.severity]=(t[p.severity]||0)+1,t),{});
const loaded=scene.listClientScripts({mapPath:deliverable,includeSource:true}).scripts;
assert.equal(loaded.length,57);
const readback=path.join(root,'work',stage,'work','readback');
fs.mkdirSync(readback,{recursive:true});
const scriptHashes={};
for (let i=0;i<loaded.length;i++) {
  const entry=loaded[i], old=baseScripts[i];
  assert.equal(entry.name,old.name);
  assert.equal(entry.scriptId,old.scriptId);
  assert.equal(entry.source,changed.includes(entry.name)?src.get(entry.name):old.source);
  const b=Buffer.from(entry.source);
  fs.writeFileSync(path.join(readback,entry.name+'.lua'),b);
  scriptHashes[entry.name]=hash(b);
}
const sizeLine=execFileSync(PY,[path.join(lab,'tools','stage_save_size.py'),deliverable]).toString().trim();
const stageSave=Number(sizeLine.split(' ')[0]);
assert(stageSave<=19.80,'stage-save size over 19.80: '+stageSave);
const result={stage,verificationOnly:true,parts:[...parts],stageSaveSize:stageSave,loadTier:'high',sha256:hash(contents),
 baseStage:receipt.stage,baseSha256:receipt.sha256,sourceCommit,readbackScripts:loaded.length,changedScripts:changed,
 gilBytes:{before:original.length,after:contents.length},scriptCeiling:CEILING,
 scriptBytes:Object.fromEntries(changed.map(n=>[n,{before:bytes(before.get(n)),after:bytes(src.get(n))}])),
 tables:packReport,nonScriptFieldsPreserved:true,
 clientCheck:{before:tally(check(baseline)),after:tally(check(deliverable))},scriptHashes,
 status:'local build; headless checks in evidence; not imported into the game'};
fs.mkdirSync(path.join(root,'evidence'),{recursive:true});
fs.writeFileSync(path.join(root,'evidence',stage+'-build.json'),JSON.stringify(result,null,2)+'\n',{flag:'wx'});
console.log(stage,result.sha256,changed,stageSave,JSON.stringify(result.clientCheck));
