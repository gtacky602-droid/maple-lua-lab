import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {gunzipSync, inflateRawSync} from 'node:zlib';
import {nativeBytes} from './chapter-sheet-profiles.mjs';

const root=path.resolve(import.meta.dirname,'..');
const original=JSON.parse(fs.readFileSync(path.join(root,'assets/canopy-fungus-sheet-poses-v2-protected.json')));
const streams=JSON.parse(gunzipSync(fs.readFileSync(path.join(import.meta.dirname,'canopy-ordered-guide/streams.json.gz'))));
function replaceOnce(text,before,after){
 assert.equal(text.split(before).length,2,'expected exact canopy anchor: '+before.slice(0,70));
 return text.replace(before,()=>after);
}
export function installCanopyGuideProfiles(source){
 assert.deepEqual(Object.keys(streams).sort(),Object.keys(original.poses).sort());
 for(const [pose,profiles] of Object.entries(streams)){
  const rows=source.split('\n').filter(row=>row.startsWith('canopySheetArt.'+pose+'=makeArt('));
  assert.equal(rows.length,1);
  for(const [key,encoded] of Object.entries(profiles)){
   assert(['legacy','h48c32'].includes(key));
   const id=rows[0].match(new RegExp(key+'=(-[0-9]+)'))[1];
   const row=original.poses[pose].profile[key];
   const old=Buffer.from(row.data,'base64'),data=Buffer.from(encoded,'base64');
   if(key==='legacy')assert.deepEqual(inflateRawSync(old),inflateRawSync(data));
   const prefix='profiles['+id+']={'+row.width+','+row.height+',';
   const before=prefix+row.colors+',"'+nativeBytes(old)+'"}';
   const type=key==='legacy'?row.colors:'"paintGuide"';
   source=replaceOnce(source,before,prefix+type+',"'+nativeBytes(data)+'"}');
  }
 }
 return source;
}
export function installCanopyGuideDecoder(source){
 const start="if type(p[3])=='number'then";
 const end="local obj={width=p[1],height=p[2],runs=runs};cache[id]=obj;return obj\nend\nlocal function makeArt";
 for(const [anchor,file] of [[start,'chapter_guide_header.lua'],[end,'chapter_guide_runs.lua']]){
  const code=fs.readFileSync(path.join(root,'tools',file),'utf8').trim().replaceAll('\r','');
  source=replaceOnce(source,anchor,code+'\n'+anchor);
 }
 return source;
}
