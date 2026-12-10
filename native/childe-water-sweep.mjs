import assert from 'node:assert/strict';
export function installChildeWaterSweep(source,canonical){
 const start=' local function waterSweepPose(c)',end=' local function childePose(w,c)';
 const observe=' function controller.observe(f,s,w,spec,mode,profile)';
 const body='C.drawTallerHumanArt(f,C.childeWeeklyArt.human,e.x-s.camera,e.y,e.drawHeight,mode,profile,e.dir>0)';
 for(const [file,needle] of [[canonical,start],[canonical,end],[source,observe],[source,body]]) assert.equal(file.split(needle).length,2,'Expected one '+needle);
 assert(!source.includes(start));
 const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
 return source.replace(observe,()=>helper+observe).replace(body,()=>`local pose=waterSweepPose(c)
   if pose then C.drawBossPose(f,C.childeWeeklyArt.human,e.x-s.camera,e.y,e.drawHeight,mode,profile,pose,nil,3,e.dir>0,.25)
   else ${body} end`);
}
