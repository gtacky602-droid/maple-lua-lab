import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// The false moon (main #562, order-44 sheet) and the heretic (main #564, order-45 sheet), both
// redrawn at six heads, for the packed stage. Each new idle replaces the old idle record
// (art[787], art[788]; records 2347-2352 are removed) so the first frame is the reference art.
// bodyPose is main's function in both modules (the false moon's rules table is ag when packed).
// Every cell faces right and is drawn at its legacy height (idle 116 px head top to sole).
// Hit timing, zones and damage are not touched.

export const FALSE_MOON_POSES=['idle','low','point','palm','guard','float','lean','drop','spread','staff'];
export const HERETIC_POSES=['idle','palm','direct','fist','spread','throw','raise','collapse','rise'];
export const OLD_IDLES={falseMoon:787,heretic:788,profiles:[2347,2348,2349,2350,2351,2352]};

export const falseMoonRedrawChunks=lab=>poseChunks(lab,'falseMoonRedrawPoseArt',
  Object.fromEntries(FALSE_MOON_POSES.map(p=>[p,`false-moon-weekly-${p}-sprites-v1.json`])),-45301,{h32:false});
export const hereticRedrawChunks=lab=>poseChunks(lab,'hereticRedrawPoseArt',
  Object.fromEntries(HERETIC_POSES.map(p=>[p,`heretic-weekly-${p}-sprites-v1.json`])),-45401,{h32:false});

const cells=(table,poses)=>poses.filter(p=>p!=='idle').map(p=>`["${p}"]=assert(ctx.${table}.${p})`).join(',');
export function installRedrawReference(source) {
  let s=replaceOnce(source,'refs[540]={["idle"]=art[787]}\n',replaceArtSlot(787,'ctx.falseMoonRedrawPoseArt.idle')
    +'refs[540]={["idle"]=art[787],'+cells('falseMoonRedrawPoseArt',FALSE_MOON_POSES)+'}\n');
  s=replaceOnce(s,'refs[545]={["idle"]=art[788]}\n',replaceArtSlot(788,'ctx.hereticRedrawPoseArt.idle')
    +'refs[545]={["idle"]=art[788],'+cells('hereticRedrawPoseArt',HERETIC_POSES)+'}\n');
  return s;
}

const cut=(canonical,start,stop)=>{
  assert.equal(canonical.split(start).length,2,start);
  return canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
};

// False moon, modules["weekly-false-moon"]: k=controller, ag=rules, ax=back, bF=idle, aZ=hover,
// aJ=exposure, aS=rear rect, br,au=mode,profile. Shadow height from main's spec (128 -> 100).
export function installFalseMoonRedrawController(source, canonical) {
  const helper=cut(canonical,' local function bodyPose(w,c)',' controller.bodyPose=bodyPose\n');
  assert(helper.includes("'spread'") && helper.includes('rules[k]'));
  const packed=helper.replace('if rules[k] then','if ag[k] then');
  assert(!packed.includes('rules'));
  return editModule(source,'weekly-false-moon',module=>{
    let s=module;
    assert(!s.includes('bodyPose'));
    s=replaceOnce(s,'function k.observe(f,s,w,spec,br,au)\n',packed+' k.bodyPose=bodyPose\nfunction k.observe(f,s,w,spec,br,au)\n');
    s=replaceOnce(s,'C.drawTallerHumanArt(ax,bF,e.x-s.camera,e.y-aZ,aJ and 136 or 148,br,au,e.dir>0)\n',
      "-- Key poses (main #562): the drop pose carries the exposure crouch, no shrink on top. The staff\n"
      +"-- is the old idle's detached staff (facing left) scaled from the old 136.88 px idle to 116 px.\n"
      +"v.pose=bodyPose(w,c)\nlocal body=C.falseMoonWeeklyArt[v.pose]\n"
      +"C.drawTallerHumanArt(ax,C.falseMoonWeeklyArt.staff,e.x-s.camera,e.y-aZ,148*116/136.88,br,au,e.dir>0)\n"
      +"if br~='rect' then C.nativeWeeklyPoseTiles[ax.draws[#ax.draws]]=C.falseMoonWeeklyArt.staff end\n"
      +"C.drawTallerHumanArt(ax,body,e.x-s.camera,e.y-aZ,body.legacyHeight,br,au,e.dir<0)\n"
      +"if br~='rect' then C.nativeWeeklyPoseTiles[ax.draws[#ax.draws]]=body end\n");
    s=replaceOnce(s,"C.drawTallerHumanArt(ax,bF,F.x-s.camera,y,128,br,au,false,.64)\nlocal bs=({M.ice,M.violet,M.water})[i]\naS(F.x-5,y-140,10,9,bs);aS(F.x-3,y-144,6,17,bs)\n",
      "-- The shadows: the new idle (facing right) mirrored to keep facing left, 100 px; the glow\n"
      +"-- 22 px above the head, as main.\n"
      +"C.drawTallerHumanArt(ax,bF,F.x-s.camera,y,100,br,au,true,.64)\n"
      +"local bs=({M.ice,M.violet,M.water})[i]\nlocal head=y-100-22\n"
      +"aS(F.x-5,head,10,9,bs);aS(F.x-3,head-4,6,17,bs)\n");
    return s;
  });
}

// Heretic, modules["weekly-heretic"]: q=controller, ax=back, aQ=hover, aU,aC=mode,profile.
export function installHereticRedrawController(source, canonical) {
  const helper=cut(canonical,' local reach={',' controller.bodyPose=bodyPose\n');
  assert(helper.includes(' local function bodyPose(c)') && !helper.includes("'hold'"));
  return editModule(source,'weekly-heretic',module=>{
    let s=module;
    assert(!s.includes('bodyPose'));
    s=replaceOnce(s,'function q.observe(f,s,w,j,aU,aC)\n',helper+' q.bodyPose=bodyPose\nfunction q.observe(f,s,w,j,aU,aC)\n');
    s=replaceOnce(s,'C.drawTallerHumanArt(ax,C.hereticWeeklyArt.idle,e.x-s.camera,e.y-aQ,144,aU,aC,e.dir>0)\n',
      "-- Key poses (main #564), each at its legacy height; the cells face right.\n"
      +"v.pose=bodyPose(c)\nlocal body=C.hereticWeeklyArt[v.pose]\n"
      +"C.drawTallerHumanArt(ax,body,e.x-s.camera,e.y-aQ,body.legacyHeight,aU,aC,e.dir<0)\n"
      +"if aU~='rect' then C.nativeWeeklyPoseTiles[ax.draws[#ax.draws]]=body end\n");
    return s;
  });
}
