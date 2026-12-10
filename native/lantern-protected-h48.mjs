import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {gunzipSync} from 'node:zlib';
import {nativeBytes} from './chapter-sheet-profiles.mjs';

const root=path.resolve(import.meta.dirname,'..');
const shipped=JSON.parse(fs.readFileSync(path.join(root,'assets/lantern-chapter-sheet-poses-v1.json')));
const candidate=JSON.parse(gunzipSync(fs.readFileSync(path.join(root,'evidence/lantern-projected-r487/candidate-profiles.json.gz'))));
export function installLanternProtectedH48(source){
 assert.deepEqual(Object.keys(candidate).sort(),Object.keys(shipped.poses).sort());
 for(const [pose,row] of Object.entries(candidate)){
  const original=shipped.poses[pose].profile.h48c32;
  assert.deepEqual([row.width,row.height,row.colors],[original.width,original.height,original.colors]);
  const declarations=source.split('\n').filter(line=>line.startsWith('lanternSheetArt.'+pose+'=makeArt('));
  assert.equal(declarations.length,1,pose);
  const id=declarations[0].match(/,h48c32=(-\d+),h32c16=/)[1];
  function record(profile){
   const data=nativeBytes(Buffer.from(profile.data,'base64'));
   return 'profiles['+id+']={'+[profile.width,profile.height,profile.colors,'"'+data+'"'].join(',')+'}';
  }
  const before=record(original);
  assert.equal(source.split(before).length,2,'expected one shipped h48c32 record for '+pose);
  source=source.replace(before,()=>record(row));
 }
 return source;
}
