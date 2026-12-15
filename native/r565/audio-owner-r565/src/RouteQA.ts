// @gsts:entry
import {g,defineSignal} from 'genshin-ts/runtime/core';
// Isolated RouteQA v2: adds off-field ownership cleanup and clean re-entry.
const Receipt=defineSignal('client:Maple_IsolatedOwnerRouteQA',[['player','entity'],['edge','float']] as const);
g.server({id:1073741826,name:'_GSTS_MapleIsolatedOwnerRouteQA',prefix:false,variables:{mode:0n,owned:0n}}).on('whenPlayerTeleportCompletes',(evt,f)=>{
  const owner=evt.playerEntity;
  if(f.queryGuidByEntity(owner)===evt.playerGuid && f.queryGuidByEntity(f.getSelfEntity())===evt.playerGuid){
    if(f.queryIfEntityIsOnTheField(owner)){
      if(f.get('mode')===1n && f.get('owned')===0n){
        f.modifyPlayerBackgroundMusic(owner,10065n,0,76,50n,true,0,1,false);
        f.startPausePlayerBackgroundMusic(owner,true);
        f.set('owned',1n);
        f.sendSignal(Receipt,owner,1);
      } else if(f.get('mode')===2n && f.get('owned')===1n){
        f.startPausePlayerBackgroundMusic(owner,false);
        f.set('owned',0n);
        f.sendSignal(Receipt,owner,0);
      }
    } else if(f.get('mode')===2n && f.get('owned')===1n){
      f.set('owned',0n);
    }
  }
}).on('whenAllPlayerSCharactersAreDown',(evt,f)=>{
  const owner=evt.playerEntity;
  if(f.get('owned')===1n && f.queryGuidByEntity(owner)===f.queryGuidByEntity(f.getSelfEntity())){
    if(f.queryIfEntityIsOnTheField(owner)){
      f.startPausePlayerBackgroundMusic(owner,false);
      f.set('owned',0n);
      f.sendSignal(Receipt,owner,0);
    } else {
      f.set('owned',0n);
    }
  }
});
