import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce} from './weekly-pose-sheet.mjs';

// Key poses of Azhdaha (#542) and the narwhal's phantom (#548) for the packed stage. Each pose
// function is copied from main unchanged; only the body draw of the packed module is replaced.
// The phantom stores h48c32 only (h32c16 points at it); Azhdaha stores both (see below). The packed Azhdaha has
// no element seams, so main's per-pose seam table is not needed. Hit timing, zones and damage are
// not touched.

const cut=(canonical,start,stop)=>{
  assert.equal(canonical.split(start).length,2,start);
  assert.equal(canonical.split(stop).length,2,stop);
  const a=canonical.indexOf(start), b=canonical.indexOf(stop);
  assert(b>a);
  return canonical.slice(a,b);
};
const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
const files=(prefix,poses)=>Object.fromEntries(poses.map(p=>[camel(p),`${prefix}-${p}-sprites-v1.json`]));
const reference=(source,anchor,table,poses)=>{
  assert(anchor.endsWith('}\n'));
  const added=poses.map(p=>`["${p}"]=assert(ctx.${table}.${camel(p)})`).join(',');
  return replaceOnce(source,anchor,anchor.slice(0,-2)+','+added+'}\n');
};

// ---- Azhdaha (MapleLogic010, modules["weekly-azhdaha"]): P=controller, drawBody(x,y,h,...) ----
export const AZHDAHA_POSES=['shoulder','hip','coil','tail','horn','brow','recoil','brace'];
// Azhdaha keeps h32c16: the packed warped casts (castArt) resample the h32c16 grid, 16 colours like
// the idle's; resampling the 32-colour h48c32 instead raised WZ02's foreground past one grid step.
export const azhdahaPoseChunks=lab=>poseChunks(lab,'azhdahaWeeklyPoseArt',files('azhdaha-weekly',AZHDAHA_POSES),-44701);
export const installAzhdahaPoseReference=source=>reference(source,'refs[507]={["idle"]=art[771]}\n','azhdahaWeeklyPoseArt',AZHDAHA_POSES);
export function installAzhdahaPoseController(source,canonical){
  const helper=cut(canonical,' local function bodyPose(c)\n',' boss.bodyPose=bodyPose\n');
  return editModule(source,'weekly-azhdaha',module=>{
    let s=module;
    assert(!s.includes('bodyPose'));
    s=replaceOnce(s,'function P.observe(f,s,w,spec,bb,af)\n',helper+' P.bodyPose=bodyPose\nfunction P.observe(f,s,w,spec,bb,af)\n');
    // The cast grid used to be one cached picture of the idle; it is now cached per pose.
    s=replaceOnce(s,' local absorptionArt\n',' local absorptionArt={}\n');
    s=replaceOnce(s,'  if absorptionArt then return absorptionArt end\n','  if absorptionArt[art] then return absorptionArt[art] end\n');
    s=replaceOnce(s,'  absorptionArt={source=art.source,box=art.box,anchorX=art.anchorX,profiles={legacy={width=width,height=height,runs=runs}}}\n  return absorptionArt\n',
      '  absorptionArt[art]={source=art.source,box=art.box,anchorX=art.anchorX,profiles={legacy={width=width,height=height,runs=runs}}}\n  return absorptionArt[art]\n');
    // Key poses (main #542) at their legacy height against the 220 px idle grid; the defeat
    // fade shows the brow pose, as main's.
    s=replaceOnce(s,'   local body={draws={}}\n   local art=C.azhdahaWeeklyArt.idle\n',
      "   local body={draws={}}\n   local art=C.azhdahaWeeklyArt[e.hp>0 and bodyPose(c) or 'brow']\n   h=h*art.legacyHeight/220\n");
    s=replaceOnce(s,'else C.drawFieldDisplayArt(body,art,x,y,h,mode,profile,flip) end\n',
      "else C.drawFieldDisplayArt(body,art,x,y,h,mode,profile,flip);if mode~='rect' then C.nativeWeeklyPoseTiles[body.draws[#body.draws]]=art end end\n");
    return s;
  });
}

// ---- Narwhal phantom (MapleLogic011, modules["weekly-narwhal"]): q=controller, I=shadow, ay=back ----
export const NARWHAL_POSES=['phantom-ready','phantom-vertical','phantom-horizontal','phantom-spin','phantom-throw','phantom-gather','phantom-collapse'];
export const narwhalPoseChunks=lab=>poseChunks(lab,'narwhalWeeklyPoseArt',files('narwhal-weekly',NARWHAL_POSES),-44801,{h32:false});
export const installNarwhalPoseReference=source=>reference(source,'refs[524]={["whale"]=art[780],["shadow"]=art[781]}\n','narwhalWeeklyPoseArt',NARWHAL_POSES);
export function installNarwhalPoseController(source,canonical){
  const helper=cut(canonical,' local phantomFacesLeft=',' controller.phantomPose=phantomPose\n');
  return editModule(source,'weekly-narwhal',module=>{
    let s=module;
    assert(!s.includes('phantomPose'));
    s=replaceOnce(s,'function q.observe(f,s,w,spec,br,as)\n',helper+' q.phantomPose=phantomPose\nfunction q.observe(f,s,w,spec,br,as)\n');
    s=replaceOnce(s,'local aq=c and c.successUntil and 123 or 140\nC.drawTallerHumanArt(ay,C.narwhalWeeklyArt.shadow,I.x-s.camera,spec.floorY,aq,br,as,I.dir<0)\n',
      "-- Phantom key poses (main #548): the kneeling collapse replaces the old 123 px squash.\n"
      +"local pose=phantomPose(c)\nlocal art=C.narwhalWeeklyArt[pose]\n"
      +"C.drawTallerHumanArt(ay,art,I.x-s.camera,spec.floorY,140*art.legacyHeight/140,br,as,(I.dir<0)~=(phantomFacesLeft[pose]==true))\n"
      +"if br~='rect' then C.nativeWeeklyPoseTiles[ay.draws[#ay.draws]]=art end\n");
    return s;
  });
}
