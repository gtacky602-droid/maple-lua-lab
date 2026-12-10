import assert from 'node:assert/strict';

// MapleLogic005 must expose drawBossPose (installWeeklyMotionArt on R452).
export function installRaidenArmMotion(source, canonical) {
 const helper=' local function giantArmPose(c)';
 const end=' function controller.observe(f,s,w,spec,mode,profile)';
 const observe='function z.observe(f,s,w,spec,bl,al)';
 const old='C.drawFieldDisplayArt(f,bE,e.x-s.camera,e.y,h,bl,al,e.dir>0)';
 for(const [text,anchor] of [[canonical,helper],[canonical,end],[source,observe],[source,old]]) {
  assert.equal(text.split(anchor).length,2,'Expected one '+anchor);
 }
 assert(!source.includes(helper),'Raiden arm motion already installed');
 const shape=canonical.slice(canonical.indexOf(helper),canonical.indexOf(end));
 return source.replace(observe,()=>shape+observe).replace(old,()=>`local pose=giantArmPose(c)
if pose then C.drawBossPose(f,bE,e.x-s.camera,e.y,h,bl,al,pose,nil,5,e.dir>0)
else ${old} end`);
}
