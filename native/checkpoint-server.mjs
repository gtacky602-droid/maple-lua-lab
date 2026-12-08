export const checkpointRecords = 9;
// 500 three-byte characters fit the largest fragment verified in the native client.
export const fragmentCharacters = 500;
export const archiveKey = '1_chip_2';

// Assemble the complete revision before updating the single persistent slot.
export function checkpointServer(graphId) {
  const indices = Array.from({length:checkpointRecords}, (_,index)=>index);
  const variables = indices.flatMap(i=>[`fragment${i}: ''`,`stamp${i}: 0n`]);
  const buffer = indices.map(i=>`
    if (part===${i}n && f.get('stamp${i}')!==revision) {
      f.set('stamp${i}',revision);
      f.set('fragment${i}',evt.params.fragment);
      f.set('received',f.get('received')+1n);
    }`).join('');
  const assemble = indices.map(i=>`
        f.setCustomVariable(player,'MAPLE_TEXT_${i}',f.get('fragment${i}'),false);
        f.setCustomVariable(player,'MAPLE_REVISION_${i}',revision,false);`).join('');

  return `/// <reference types="genshin-ts" />
import {g,defineSignal} from 'genshin-ts/runtime/core';

const LOAD=defineSignal('Maple_ArchiveLoad',[] as const);
const STORE=defineSignal('Maple_ArchiveStore',[
  ['revision','int'],['part','int'],['fragment','str'],
] as const);
const PART=defineSignal('client:Maple_ArchivePart',[
  ['target','entity'],['part','int'],['fragment','str'],
] as const);
const END=defineSignal('client:Maple_ArchiveLoaded',[
  ['target','entity'],['status','int'],['revision','int'],
] as const);
const ACK=defineSignal('client:Maple_ArchiveSaved',[['target','entity'],['revision','int']] as const);

g.server({id:${graphId},name:'_GSTS_MapleArchive',variables:{
  lastRevision:0n,
  pendingRevision:0n,
  received:0n,
  readOK:0n,
  ready:0n,
  ${variables.join(',\n  ')},
}}).onSignal(LOAD,(_evt,f)=>{
  const players=f.getListOfPlayerEntitiesOnTheField();
  if (f.getListLength(players)===1n) {
    const player=f.getCorrespondingValueFromList(players,0n);
    const records=f.getCustomVariable(player,'${archiveKey}').asType('int_list');
    const length=f.getListLength(records);
    f.set('ready',0n);
    if (length===0n) {
      f.set('lastRevision',0n);
      f.set('ready',1n);
      f.sendSignal(END,player,0n,0n);
    } else if (length===${checkpointRecords}n) {
      f.set('readOK',0n);
      for(let part=0n;part<${checkpointRecords}n;part+=1n) {
        f.setCustomVariable(player,'MAPLE_MEMBER_SOURCE',f.getCorrespondingValueFromList(records,part),false);
        const fragment=f.getCustomVariable(player,'MAPLE_READ_TEXT').asType('str');
        const revision=f.getCustomVariable(player,'MAPLE_READ_REVISION').asType('int');
        if (part===0n) f.set('lastRevision',revision);
        if (revision>0n && revision===f.get('lastRevision')) {
          f.set('readOK',f.get('readOK')+1n);
          f.sendSignal(PART,player,part,fragment);
        }
      }
      if (f.get('readOK')===${checkpointRecords}n) {
        f.set('ready',1n);
        f.sendSignal(END,player,1n,f.get('lastRevision'));
      } else {
        f.sendSignal(END,player,-1n,0n);
      }
    } else {
      f.sendSignal(END,player,-1n,0n);
    }
  }
}).onSignal(STORE,(evt,f)=>{
  const players=f.getListOfPlayerEntitiesOnTheField();
  if (f.getListLength(players)===1n && f.get('ready')===1n) {
    const player=f.getCorrespondingValueFromList(players,0n);
    const revision=evt.params.revision;
    const part=evt.params.part;
    if (revision===f.get('lastRevision') && revision>0n) {
      f.sendSignal(ACK,player,revision);
    } else if (revision>f.get('lastRevision') && revision<=2147483647n && revision>=f.get('pendingRevision') &&
      part>=0n && part<${checkpointRecords}n) {
      if (revision>f.get('pendingRevision')) {
        f.set('pendingRevision',revision);
        f.set('received',0n);
      }
      ${buffer}
      if (f.get('received')===${checkpointRecords}n && f.get('fragment0')!=='') {
        ${assemble}
        const snapshot=f.getCustomVariable(player,'MAPLE_MAKE_ARCHIVE').asType('int_list');
        f.setCustomVariable(player,'${archiveKey}',snapshot,false);
        f.set('lastRevision',revision);
        f.sendSignal(ACK,player,revision);
      }
    }
  }
});
`;
}
