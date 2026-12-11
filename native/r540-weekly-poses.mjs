import assert from 'node:assert/strict';
import {poseChunks,installPoseReference,editModule,replaceOnce} from './weekly-pose-sheet.mjs';

// Key poses of Childe's bow form (#543), the Signora's cryo form (#544), the Raiden Shogun's
// naginata (#545) and the Knave's single scythe (#547) for the packed stage. Each boss's pose
// function is copied from main unchanged; only the body draw of the packed module is replaced.
// The native view draws these bodies from h48c32 only, so h32c16 points at the h48c32 record
// (the quality of each boss's idle on screen). Hit timing, zones and damage are not touched.

const cut=(canonical,start,stop)=>{
  assert.equal(canonical.split(start).length,2,start);
  assert.equal(canonical.split(stop).length,2,stop);
  const a=canonical.indexOf(start), b=canonical.indexOf(stop);
  assert(b>a);
  return canonical.slice(a,b);
};
const files=(prefix,poses)=>Object.fromEntries(poses.map(p=>[p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase()),`${prefix}-${p}-sprites-v1.json`]));
// Lua keys keep main's dashed names; the ctx tables use camel case.
const reference=(source,anchor,table,poses)=>{
  assert(anchor.endsWith('}\n'));
  const added=poses.map(p=>`["${p}"]=assert(ctx.${table}.${p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase())})`).join(',');
  return replaceOnce(source,anchor,anchor.slice(0,-2)+','+added+'}\n');
};
const tile=(layer,mode,art)=>`if ${mode}~='rect' then C.nativeWeeklyPoseTiles[${layer}.draws[#${layer}.draws]]=${art} end\n`;

// ---- Childe (MapleLogic009, modules["weekly-childe"], plain names) ----
export const CHILDE_POSES=['bow-ready','bow-raise','bow-draw','bow-loose','bow-redraw','bow-lower'];
export const childePoseChunks=lab=>poseChunks(lab,'childeWeeklyPoseArt',files('childe-weekly',CHILDE_POSES),-44301,{h32:false});
export const installChildePoseReference=source=>reference(source,'refs[504]={["human"]=art[32],["foul"]=art[770]}\n','childeWeeklyPoseArt',CHILDE_POSES);
export function installChildePoseController(source,canonical){
  const helper=cut(canonical,' local function bowPose(w,c)\n',' controller.bodyPose=bowPose\n');
  return editModule(source,'weekly-childe',module=>{
    let s=module;
    assert(!s.includes('bowPose'));
    s=replaceOnce(s,' function controller.observe(',helper+' controller.bodyPose=bowPose\n function controller.observe(');
    s=replaceOnce(s,
      "  if w.form==3 then\n   C.drawFieldDisplayArt(f,C.childeWeeklyArt.foul,e.x-s.camera,e.y,e.drawHeight,mode,profile,e.dir>0)\n  else\n",
      "  -- Bow key poses (main #543): the sheet pose carries the draw and release, and the water bow.\n"
      +"  local bow=bowPose(w,c)\n"
      +"  if bow then\n   local art=C.childeWeeklyArt[bow]\n"
      +"   C.drawTallerHumanArt(f,art,e.x-s.camera,e.y,e.drawHeight*art.legacyHeight/100,mode,profile,e.dir>0)\n"
      +"   "+tile('f','mode','art')
      +"  elseif w.form==3 then\n   C.drawFieldDisplayArt(f,C.childeWeeklyArt.foul,e.x-s.camera,e.y,e.drawHeight,mode,profile,e.dir>0)\n  else\n");
    s=replaceOnce(s,"  if w.form==2 then\n   rect(e.x-34,e.y-82,68,2,'#6b4b99')",
      "  if bow then\n   -- The water bow is drawn in the sheet pose; the rectangle bow is kept for the other forms.\n  elseif w.form==2 then\n   rect(e.x-34,e.y-82,68,2,'#6b4b99')");
    return s;
  });
}

// ---- Signora (MapleLogic010, modules["weekly-signora"]): A=controller, j=element, bw,aw=mode,profile ----
export const SIGNORA_POSES=['frost-ready','frost-lift','frost-turn','frost-close','frost-pull','frost-point','frost-send','frost-lower'];
export const signoraPoseChunks=lab=>poseChunks(lab,'signoraWeeklyPoseArt',files('signora-weekly',SIGNORA_POSES),-44401,{h32:false});
export const installSignoraPoseReference=source=>reference(source,'refs[510]={["cryo"]=art[772],["pyro"]=art[773]}\n','signoraWeeklyPoseArt',SIGNORA_POSES);
export function installSignoraPoseController(source,canonical){
  const helper=cut(canonical,' local function frostPose(c)\n',' controller.bodyPose=frostPose\n');
  return editModule(source,'weekly-signora',module=>{
    let s=module;
    assert(!s.includes('frostPose'));
    s=replaceOnce(s,'function A.observe(f,s,w,spec,bw,aw)\n',helper+' A.bodyPose=frostPose\nfunction A.observe(f,s,w,spec,bw,aw)\n');
    s=replaceOnce(s,'elseif not e.underground then\nC.drawTallerHumanArt(f,C.signoraWeeklyArt[j],e.x-s.camera,e.y,e.drawHeight,bw,aw,e.dir>0)\nend\n',
      "elseif not e.underground then\nif j=='cryo' then\n"
      +"-- Cryo key poses (main #544) at their legacy height against the 112 px idle grid.\n"
      +"local art=C.signoraWeeklyArt[frostPose(c)]\n"
      +"C.drawTallerHumanArt(f,art,e.x-s.camera,e.y,e.drawHeight*art.legacyHeight/112,bw,aw,e.dir>0)\n"
      +tile('f','bw','art')
      +"else\nC.drawTallerHumanArt(f,C.signoraWeeklyArt[j],e.x-s.camera,e.y,e.drawHeight,bw,aw,e.dir>0)\nend\nend\n");
    return s;
  });
}

// ---- Raiden (MapleLogic010, modules["weekly-raiden"]): z=controller, U=armored, bE=art, H=rect ----
export const RAIDEN_POSES=['glaive-ready','glaive-sweep','glaive-turn','glaive-spin','glaive-final','glaive-lower'];
export const raidenPoseChunks=lab=>poseChunks(lab,'raidenWeeklyPoseArt',files('raiden-weekly',RAIDEN_POSES),-44501,{h32:false});
export const installRaidenPoseReference=source=>reference(source,'refs[513]={["armored"]=art[774],["normal"]=art[775]}\n','raidenWeeklyPoseArt',RAIDEN_POSES);
export function installRaidenPoseController(source,canonical){
  const helper=cut(canonical,' local facesRight=',' controller.bodyPose=glaivePose\n');
  return editModule(source,'weekly-raiden',module=>{
    let s=module;
    assert(!s.includes('glaivePose'));
    s=replaceOnce(s,'function z.observe(f,s,w,spec,bl,al)\n',helper+' z.bodyPose=glaivePose\nfunction z.observe(f,s,w,spec,bl,al)\n');
    // While the naginata is held (weapon 1) the sheet pose carries it; the rectangle polearm and
    // the plain body are drawn only for the other weapon, as in main.
    s=replaceOnce(s,'else\nC.drawTallerHumanArt(f,bE,e.x-s.camera,e.y,h,bl,al,e.dir<0)\nend\nif not U then\n',
      "elseif w.weapon==1 then\n-- Naginata key poses (main #545), h*legacy/112; turn and lower face right in the sheet.\n"
      +"local pose=glaivePose(w,c)\nlocal art=C.raidenWeeklyArt[pose]\n"
      +"C.drawTallerHumanArt(f,art,e.x-s.camera,e.y,h*art.legacyHeight/112,bl,al,(e.dir>0)~=(facesRight[pose]==true))\n"
      +tile('f','bl','art')
      +"else\nC.drawTallerHumanArt(f,bE,e.x-s.camera,e.y,h,bl,al,e.dir<0)\nend\nif not U and w.weapon~=1 then\n");
    return s;
  });
}

// ---- Knave (MapleLogic011, modules["weekly-knave"]): aC=back, aL=double, K=height, bs,aM=mode,profile ----
export const KNAVE_POSES=['scythe-ready','scythe-sweep','scythe-turn','scythe-hook','scythe-reap','scythe-throw','scythe-lean'];
export const knavePoseChunks=lab=>poseChunks(lab,'knaveWeeklyPoseArt',files('knave-weekly',KNAVE_POSES),-44601,{h32:false});
export const installKnavePoseReference=source=>reference(source,'refs[527]={["single"]=art[782],["double"]=art[783]}\n','knaveWeeklyPoseArt',KNAVE_POSES);
export function installKnavePoseController(source,canonical){
  const observe='function m.observe(f,s,w,spec,bs,aM)\n';
  const helper=cut(canonical,' local function singleStep(id,t,c)\n',' controller.singlePose=singlePose\n');
  return editModule(source,'weekly-knave',module=>{
    let s=module;
    assert(!s.includes('singlePose'));
    s=replaceOnce(s,observe,helper+observe);
    s=replaceOnce(s,"C.drawTallerHumanArt(aC,C.knaveWeeklyArt[aL and'double'or'single'],e.x-s.camera,e.y,K,bs,aM,e.dir<0)\n",
      "if aL then C.drawTallerHumanArt(aC,C.knaveWeeklyArt.double,e.x-s.camera,e.y,K,bs,aM,e.dir<0)\nelse\n"
      +"-- Single-scythe key poses (main #547): the sheet pose carries the stance, no exposure shrink.\n"
      +"local art=C.knaveWeeklyArt[singlePose(c)]\n"
      +"C.drawTallerHumanArt(aC,art,e.x-s.camera,e.y,112*art.legacyHeight/112,bs,aM,e.dir<0)\n"
      +tile('aC','bs','art')
      +"end\n");
    return s;
  });
}
