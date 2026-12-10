import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {inflateRawSync} from 'node:zlib';
import {nativeBytes} from '../native/chapter-sheet-profiles.mjs';

const [project,base,output,kind,payload,fallback]=process.argv.slice(2);
const lab=path.resolve(import.meta.dirname,'..');
const lib=path.join(path.resolve(project),'milimiliastra/projects/local-runtime-read-api-r6/workspace/upstream/miliastra-mcp/src');
const scene=await import(pathToFileURL(path.join(lib,'scene-save.mjs')));
const wire=await import(pathToFileURL(path.join(lib,'scene/wire.mjs')));
const json=file=>JSON.parse(fs.readFileSync(file));
const scripts=file=>scene.listClientScripts({mapPath:file,includeSource:true}).scripts;
const before=scripts(base);
const source=name=>before.find(script=>script.name===name).source;
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const fields=bytes=>wire.fields(wire.container(bytes)).filter(field=>field.id!==2&&field.id!==50);
const original=fs.readFileSync(base);
const report=[];
const storage={
 PACK:{tag:'ordered5',decoder:'chapter_ordered_decoder.lua'},
 SORT:{tag:'orderedSpatial',decoder:'chapter_spatial_decoder.lua'},
 RECP:{tag:'paintRecipe',header:'chapter_recipe_header.lua',runs:'chapter_recipe_runs.lua'},
 FAST:{tag:'paintGuide',header:'chapter_guide_header.lua',runs:'chapter_guide_runs.lua'},
};
assert(kind==='LAMP'||kind==='SHIP'||kind==='PAIR'||storage[kind],kind);
function exact(text,anchor,value){
 assert.equal(text.split(anchor).length,2,'expected one anchor: '+anchor.slice(0,75));
 return text.replace(anchor,()=>value);
}
function profileId(text,sheet,pose,profile){
 const decl=text.split('\n').filter(row=>row.startsWith(sheet+'SheetArt.'+pose+'=makeArt('));
 assert.equal(decl.length,1);
 return decl[0].match(new RegExp(profile+'=(-[0-9]+)'))[1];
}
function replaceProfile(text,id,old,next){
 const start='profiles['+id+']={';
 const rows=text.split('\n').filter(row=>row.startsWith(start));assert.equal(rows.length,1);
 const original=rows[0].trimEnd();
 const [width,height]=original.slice(start.length).split(',').slice(0,2);
 if(old){
  const anchor='"'+nativeBytes(Buffer.from(old,'base64'))+'"';
  assert(original.endsWith(anchor+'}'));
 }
 const replacement=start+[width,height,next.tag,'"'+nativeBytes(Buffer.from(next.data,'base64'))+'"'].join(',')+'}';
 return exact(text,original,replacement);
}
function modified(variant){
 const useGuide=variant==='PAIR';
 const format=storage[useGuide?'FAST':variant];
 let text=source('MapleArt023');
 if(variant==='LAMP'){
  const lamp=json(payload);
  const stock=json(path.join(lab,'assets/lantern-chapter-sheet-poses-v1.json'));
  for(const [pose,art] of Object.entries(lamp.poses)){
   const row=art.profile.h48c32;
   text=replaceProfile(text,profileId(text,'lantern',pose,'h48c32'),stock.poses[pose].profile.h48c32.data,{tag:row.colors,data:row.data});
  }
 }else if(format){
  const stock=json(path.join(lab,'assets/canopy-fungus-sheet-poses-v2-protected.json'));
  for(const [pose,data] of Object.entries(json(payload))){
   text=replaceProfile(text,profileId(text,'canopy',pose,'h48c32'),stock.poses[pose].profile.h48c32.data,{tag:JSON.stringify(format.tag),data});
  }
 }
 if(variant==='SHIP'||useGuide){
  for(const [pose,profiles] of Object.entries(json(fallback))){
   const {old,new:data}=profiles.legacy;
   assert.deepEqual(inflateRawSync(Buffer.from(data,'base64')),inflateRawSync(Buffer.from(old,'base64')));
   const id=profileId(text,'canopy',pose,'legacy');
   const stock=json(path.join(lab,'assets/canopy-fungus-sheet-poses-v2-protected.json')).poses[pose].profile.legacy;
   assert.equal(old,stock.data);
   text=replaceProfile(text,id,old,{tag:stock.colors,data});
  }
 }
 const result={MapleArt023:text};
 if(format){
  const read=file=>fs.readFileSync(path.join(lab,'tools',file),'utf8').trim().replaceAll('\r','');
  const codec=source('MapleCodec');
  const anchors=format.decoder?[["if p[3]=='rect16'then",format.decoder]]:[
   ["if type(p[3])=='number'then",format.header],
   ["local obj={width=p[1],height=p[2],runs=runs};cache[id]=obj;return obj\nend\nlocal function makeArt",format.runs],
  ];
  result.MapleCodec=anchors.reduce((text,[anchor,file])=>exact(text,anchor,read(file)+'\n'+anchor),codec);
 }
 return result;
}
for(const variant of (kind==='PAIR'?['BASE','SHIP','PAIR']:['BASE',kind])){
 const name='H48_COMPARE_'+variant,dir=path.resolve(output,variant);
 fs.mkdirSync(dir,{recursive:true});
 const updates=variant==='BASE'?{}:modified(variant);
 let current=path.resolve(base);
 for(const [key,value] of Object.entries(updates)){
  current=scene.setClientScript({mapPath:current,name:key,source:value,outputName:name},path.join(dir,'intermediate',key)).mapPath;
 }
 const edited=fs.readFileSync(current);
 const bytes=wire.wrap(edited,wire.replace(wire.container(edited),2,2,Buffer.from(name)));
 const saved=path.join(dir,name+'.gil');
 fs.writeFileSync(saved,bytes,{flag:'wx'});
 const after=scripts(saved);assert.equal(after.length,57);
 before.forEach((s,i)=>{
  assert.deepEqual([after[i].name,after[i].scriptId,after[i].source],[s.name,s.scriptId,updates[s.name]??s.source]);
  if(updates[s.name])fs.writeFileSync(path.join(dir,s.name+'.lua'),after[i].source);
 });
 assert.deepEqual(fields(bytes),fields(original));
 assert.equal(scene.getLevelSettings({mapPath:saved}).loadTier,'high');
 report.push({kind:variant,sha256:hash(bytes),bytes:bytes.length,delta:bytes.length-(report[0]?.bytes??bytes.length),changed:Object.keys(updates),loadTier:'high',readback:after.length});
 console.log(report.at(-1));
}
fs.writeFileSync(path.join(output,'stages.json'),JSON.stringify(report,null,2));
