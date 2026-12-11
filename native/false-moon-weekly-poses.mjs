import assert from 'node:assert/strict';
import {poseChunks,installPoseReference,editModule,replaceOnce} from './weekly-pose-sheet.mjs';

// The false moon's seven key poses and detached staff (#537) for the packed stage. main's bodyPose
// is copied from weekly-false-moon.lua with the packed names (rules=ag). main draws the staff at the
// idle height and the body at legacyHeight*148/148, both without the old 12 px exposure shrink.
// The shadows keep the idle picture, as in main. Hit timing, zones and damage are not touched.

export const FALSE_MOON_POSES=['low','point','palm','guard','float','lean','drop','staff'];

export function falseMoonPoseChunks(lab) {
  return poseChunks(lab,'falseMoonWeeklyPoseArt',Object.fromEntries(FALSE_MOON_POSES.map(p=>[p,`false-moon-weekly-${p}-sprites-v1.json`])),-44101);
}

export function installFalseMoonPoseReference(source) {
  return installPoseReference(source,'refs[540]={["idle"]=art[787]}\n','falseMoonWeeklyPoseArt',FALSE_MOON_POSES);
}

// Names in the packed module: k=controller, ag=rules, ax=back, bF=idle art, aZ=hover, aJ=exposure,
// br,au=mode,profile.
export function installFalseMoonPoseController(source, canonical) {
  const start=' local function bodyPose(w,c)', stop=' controller.bodyPose=bodyPose\n';
  assert.equal(canonical.split(start).length,2);
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
  assert(helper.includes('rules[k]'));
  const packed=helper.replace('if rules[k] then','if ag[k] then');
  assert(!packed.includes('rules'));
  return editModule(source,'weekly-false-moon',module=>{
    let s=module;
    assert(!s.includes('bodyPose'));
    s=replaceOnce(s,'function k.observe(f,s,w,spec,br,au)\n',packed+' k.bodyPose=bodyPose\nfunction k.observe(f,s,w,spec,br,au)\n');
    s=replaceOnce(s,'C.drawTallerHumanArt(ax,bF,e.x-s.camera,e.y-aZ,aJ and 136 or 148,br,au,e.dir>0)\n',
      "-- Key poses (main #537): the drop pose carries the exposure crouch, so the old 12 px shrink\n"
      +"-- is not stacked on it. The staff is the idle's detached staff at its idle place.\n"
      +"v.pose=bodyPose(w,c)\nlocal body=C.falseMoonWeeklyArt[v.pose]\n"
      +"C.drawTallerHumanArt(ax,C.falseMoonWeeklyArt.staff,e.x-s.camera,e.y-aZ,148,br,au,e.dir>0)\n"
      +"if br~='rect' then C.nativeWeeklyPoseTiles[ax.draws[#ax.draws]]=C.falseMoonWeeklyArt.staff end\n"
      +"C.drawTallerHumanArt(ax,body,e.x-s.camera,e.y-aZ,body.legacyHeight*148/148,br,au,e.dir>0)\n"
      +"if br~='rect' then C.nativeWeeklyPoseTiles[ax.draws[#ax.draws]]=body end\n");
    return s;
  });
}
