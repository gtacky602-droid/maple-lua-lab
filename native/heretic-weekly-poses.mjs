import assert from 'node:assert/strict';
import {poseChunks,installPoseReference,editModule,replaceOnce} from './weekly-pose-sheet.mjs';

// The heretic's nine key poses (#541) for the packed stage. main's reach table and bodyPose are
// copied from weekly-heretic.lua unchanged; main draws the body at legacyHeight*144/150 (artHeight
// 144 against the 150 px idle grid). The idle picture stays for the anchors and other users.
// Hit timing, zones and damage are not touched.

export const HERETIC_POSES=['palm','direct','fist','spread','throw','raise','hold','collapse','rise'];

export function hereticPoseChunks(lab) {
  return poseChunks(lab,'hereticWeeklyPoseArt',Object.fromEntries(HERETIC_POSES.map(p=>[p,`heretic-weekly-${p}-sprites-v1.json`])),-44201);
}

export function installHereticPoseReference(source) {
  return installPoseReference(source,'refs[545]={["idle"]=art[788]}\n','hereticWeeklyPoseArt',HERETIC_POSES);
}

// Names in the packed module: q=controller, ax=back, aQ=hover, aU,aC=mode,profile.
export function installHereticPoseController(source, canonical) {
  const start=' local reach={', stop=' controller.bodyPose=bodyPose\n';
  assert.equal(canonical.split(start).length,2);
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
  assert(helper.includes(' local function bodyPose(c)'));
  return editModule(source,'weekly-heretic',module=>{
    let s=module;
    assert(!s.includes('bodyPose'));
    s=replaceOnce(s,'function q.observe(f,s,w,j,aU,aC)\n',helper+' q.bodyPose=bodyPose\nfunction q.observe(f,s,w,j,aU,aC)\n');
    s=replaceOnce(s,'C.drawTallerHumanArt(ax,C.hereticWeeklyArt.idle,e.x-s.camera,e.y-aQ,144,aU,aC,e.dir>0)\n',
      "-- Key poses (main #541), each at its legacy height against the 150 px idle grid.\n"
      +"v.pose=bodyPose(c)\nlocal body=C.hereticWeeklyArt[v.pose]\n"
      +"C.drawTallerHumanArt(ax,body,e.x-s.camera,e.y-aQ,body.legacyHeight*144/150,aU,aC,e.dir>0)\n"
      +"if aU~='rect' then C.nativeWeeklyPoseTiles[ax.draws[#ax.draws]]=body end\n");
    return s;
  });
}
