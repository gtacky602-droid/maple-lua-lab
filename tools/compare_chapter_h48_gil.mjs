import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {installCanopyProtectedH48} from '../native/canopy-protected-h48.mjs';
import {nativeBytes} from '../native/chapter-sheet-profiles.mjs';

const [project, output, canopyFile, layersFile, standardGil] = process.argv.slice(2).map(p=>path.resolve(p));
const lab=path.resolve(import.meta.dirname,'..');
const inputs=path.join(lab,'evidence/chapter-h48-budget');
const lib=path.join(project,'milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src');
const scene=await import(pathToFileURL(path.join(lib,'scene-save.mjs')));
const wire=await import(pathToFileURL(path.join(lib,'scene/wire.mjs')));
const read=p=>JSON.parse(fs.readFileSync(p));
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const base=standardGil ?? path.join(project,'outputs/maple-native-r454-canopy-protected/R454_CANOPY_PROTECTED.gil');
const original=fs.readFileSync(base);
if (!standardGil) assert.equal(sha(original),'0d16d4f68e793845b4342b161aa60cc9dfad350e24f28c6b57b98d0a76f24eb7');
const scripts=p=>scene.listClientScripts({mapPath:p,includeSource:true}).scripts;
const baseScripts=scripts(base), target='MapleArt023', source=baseScripts.find(s=>s.name===target).source;
const errors=p=>scene.checkClientScripts({mapPath:p}).problems.filter(v=>v.severity==='error');
const baseErrors=errors(base);
const asset=p=>read(path.join(lab,'assets',p));
const canopy=asset('canopy-fungus-sheet-poses-v2-protected.json');
const lamp=asset('lantern-chapter-sheet-poses-v1.json');

function installLamp(text, candidate) {
  const lines=text.split('\n');
  for(const [pose, before] of Object.entries(lamp.poses)) {
    const after=candidate.poses[pose];
    assert.deepEqual({...after,profile:null},{...before,profile:null});
    assert.deepEqual(after.profile.legacy,before.profile.legacy);
    assert.deepEqual(after.profile.h32c16,before.profile.h32c16);
    const decl=lines.filter(s=>s.startsWith('lanternSheetArt.'+pose+'=makeArt('));
    assert.equal(decl.length,1);
    const id=decl[0].match(/,h48c32=(-\d+),h32c16=/)[1];
    const record=p=>'profiles['+id+']={'+[p.width,p.height,p.colors,'"'+nativeBytes(Buffer.from(p.data,'base64'))+'"'].join(',')+'}';
    const existing=record(before.profile.h48c32), next=record(after.profile.h48c32);
    assert.equal(lines.filter(s=>s===existing).length,1);
    assert.notEqual(existing,next);
    lines[lines.indexOf(existing)]=next;
  }
  return lines.join('\n');
}

const fields=b=>wire.fields(wire.container(b)).filter(f=>f.id!==2 && f.id!==50);
const report={base:path.basename(base),baseSha256:sha(original),baseBytes:original.length,baseErrors,variants:[]};
fs.mkdirSync(output,{recursive:true});
const variants=[['BASE',false,0],['BRCH',true,0],['LAMP',false,1],['HALO',false,2],['BOTH',true,1],['PAIR',true,2]];
for(const [key,applyCanopy,applyLamp] of canopyFile ? variants.slice(0,2) : variants) {
  const name='H48_COMPARE_'+key, dest=path.join(output,name+'.gil');
  const eol=source.includes('\r\n')?'\r\n':'\n';
  let next=source.split(eol).join('\n');
  if(applyCanopy) {
    const candidate=read(canopyFile??path.join(inputs,'canopy-h48.json'));
    next=installCanopyProtectedH48(next,canopy,candidate);
    if(layersFile) {
      const layers=read(layersFile);
      assert.deepEqual(Object.keys(layers).sort(),Object.keys(canopy.poses).sort());
      for(const [pose,layer] of Object.entries(layers)) {
        const row=candidate.poses[pose].profile.h48c32;
        assert.deepEqual([row.width,row.height],[layer.width,layer.height]);
        const from=[row.width,row.height,row.colors,'"'+nativeBytes(Buffer.from(row.data,'base64'))+'"'].join(',');
        const to=[row.width,row.height,'"rect"','"'+nativeBytes(Buffer.from(layer.data,'base64'))+'"'].join(',');
        assert.equal(next.split(from).length,2,pose);
        next=next.replace(from,()=>to);
      }
      fs.writeFileSync(path.join(output,'MapleArt023.lua'),next,{flag:'wx'});
    }
  }
  if(applyLamp) next=installLamp(next,read(path.join(inputs,applyLamp===2?'lantern-halo2/lantern-h48.json':'lantern-h48.json')));
  next=next.split('\n').join(eol);
  const lines=next.split(eol);
  const count=source.split(eol).filter((line,i)=>line!==lines[i]).length;
  assert.equal(count,(Number(applyCanopy)+Number(Boolean(applyLamp)))*6);
  const intermediate=count?scene.setClientScript({mapPath:base,name:target,source:next,outputName:name},path.join(output,'work')).mapPath:base;
  const interim=fs.readFileSync(intermediate);
  const bytes=wire.wrap(interim,wire.replace(wire.container(interim),2,2,Buffer.from(name)));
  fs.writeFileSync(dest,bytes,{flag:'wx'});
  const saved=fs.readFileSync(dest);
  assert.deepEqual(fields(saved),fields(original));
  assert.equal(wire.one(wire.container(saved),2).toString(),name);
  assert.equal(scene.getLevelSettings({mapPath:dest}).loadTier,'high');
  assert.deepEqual(errors(dest),baseErrors);
  const readback=scripts(dest);
  assert.equal(readback.length,57);
  const changed=[];
  for(let i=0;i<57;i++){
    const s=readback[i],b=baseScripts[i];
    assert.deepEqual([s.name,s.scriptId],[b.name,b.scriptId]);
    assert.equal(s.source,s.name===target?next:b.source);
    if(s.source!==b.source) changed.push(s.name);
  }
  assert.deepEqual(changed,count?[target]:[]);
  const controlBytes=report.variants[0]?.gilBytes??saved.length;
  report.variants.push({name,applyCanopy,lantern:['shipped','candidate','halo2'][applyLamp],sha256:sha(saved),gilBytes:saved.length,deltaVsControl:saved.length-controlBytes,deltaVsOriginal:saved.length-original.length,loadTier:'high',readbackCount:readback.length,changedScripts:changed,changedPoseRecords:count,luaSourceBytes:Buffer.byteLength(next),luaDeltaBytes:Buffer.byteLength(next)-Buffer.byteLength(source),luaSha256:sha(next)});
  console.log(name,saved.length,saved.length-controlBytes);
}
assert.equal(sha(fs.readFileSync(base)),report.baseSha256);
fs.writeFileSync(path.join(output,'comparison.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'});
