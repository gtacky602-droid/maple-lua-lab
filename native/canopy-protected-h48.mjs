import assert from 'node:assert/strict';
import {nativeBytes} from './chapter-sheet-profiles.mjs';

const POSES=['idle','sporeWarning','sporeRelease','jump','landing','recover'];
function profileRecord(id,row){
 const data=nativeBytes(Buffer.from(row.data,'base64'));
 return `profiles[${id}]={${row.width},${row.height},${row.colors},"${data}"}`;
}

export function installCanopyProtectedH48(source,base,candidate){
 assert.deepEqual(Object.keys(base.poses).sort(),[...POSES].sort());
 assert.deepEqual(Object.keys(candidate.poses).sort(),[...POSES].sort());
 assert.deepEqual({...base,poses:null},{...candidate,poses:null});
 let changed=0;
 const result=source.split('\n');
 for(const pose of POSES){
  const old=base.poses[pose],next=candidate.poses[pose];
  assert.deepEqual({...old,profile:null},{...next,profile:null});
  assert.deepEqual(Object.keys(next.profile).sort(),['h32c16','h48c32','legacy']);
  assert.deepEqual(next.profile.legacy,old.profile.legacy);
  assert.deepEqual(next.profile.h32c16,old.profile.h32c16);
  const a=old.profile.h48c32,b=next.profile.h48c32;
  assert.equal(a.width,b.width);assert.equal(a.height,b.height);assert(b.colors<=32);
  const prefix=`canopySheetArt.${pose}=makeArt({anchorX=${old.anchorX},box={${old.box.join(',')}}},{`;
  const refs=result.filter(line=>line.startsWith(prefix));
  assert.equal(refs.length,1,'unknown pose/anchor mapping '+pose);
  const match=refs[0].match(/,h48c32=(-\d+),h32c16=/);
  assert(match,'missing h48c32 slot for '+pose);
  const id=Number(match[1]),existing=profileRecord(id,a),replacement=profileRecord(id,b);
  assert.notEqual(existing,replacement,pose);
  const indices=result.flatMap((line,index)=>line.startsWith(`profiles[${id}]=`)?[index]:[]);
  assert.equal(indices.length,1,'duplicate or missing profile definition '+id);
  assert.equal(result[indices[0]]===existing,true,'unexpected baseline bytes '+pose);
  result[indices[0]]=replacement;
  changed++;
 }
 assert.equal(changed,6);
 return result.join('\n');
}
