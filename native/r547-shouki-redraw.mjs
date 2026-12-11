import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// 正機の神 redrawn as the order-52 robot (main #565) for the packed stage. P1 and the overload draw
// the robot's upper body; from WN08 t90 and through P2 the nine full-body cells (fullPose is main's
// function, castShape is am when packed). The old idles (art[776] full, art[777] upper; records
// 2314-2319) become robot-hover and robot-upper, and the native upper-body crop profile (torsoLight)
// is removed with them. As in main, the terminal aim point (core ring, WN14 lock and shot) is a
// fixed 181.3 px above the floor, where both robot drawings put the chest core. Hit timing, zones
// and damage are not touched.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
export const SHOUKI_POSES=['upper','hover','lift','stomp','palms','raise','slam','spread','kneel','rise'];
export const SHOUKI_OLD={profiles:[2314,2315,2316,2317,2318,2319]};
// main's spec (content/weekly-boss-spawns.json): artHeight, coreLift, fullScale.
const ART_HEIGHT=475.311, CORE_LIFT=181.30013831258645, FULL_SCALE=0.797274;

export const shoukiRedrawChunks=lab=>poseChunks(lab,'shoukiRedrawPoseArt',
  Object.fromEntries(SHOUKI_POSES.map(p=>[camel('robot-'+p),`shouki-weekly-robot-${p}-sprites-v1.json`])),-45701,{h32:false});

export function installShoukiRedrawReference(source) {
  const T='ctx.shoukiRedrawPoseArt';
  const cells=SHOUKI_POSES.filter(p=>p!=='upper').map(p=>`["robot-${p}"]=assert(${T}.${camel('robot-'+p)})`).join(',');
  return replaceOnce(source,'refs[516]={["full"]=art[776],["upper"]=art[777]}\n',
    replaceArtSlot(776,T+'.robotHover')+replaceArtSlot(777,T+'.robotUpper')
    +'refs[516]={["full"]=art[776],["upper"]=art[777],'+cells+'}\n');
}

// modules["weekly-shouki"]: E=controller, aM=stage body, am=castShape, S=body layer, bG,bd=mode,profile.
export function installShoukiRedrawController(source, canonical) {
  const start=' local fullHold=', stop=' controller.fullPose=fullPose\n';
  assert.equal(canonical.split(start).length,2);
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop)).replaceAll('castShape(','am(');
  assert(!helper.includes('castShape'));
  return editModule(source,'weekly-shouki',module=>{
    let s=module;
    assert(!s.includes('fullPose'));
    // The upper-body crop profile of the old torso is not used by the robot.
    const a=s.indexOf('-- Original torso profile used by the upper-body viewport crop.\n');
    const endLoop=' torsoLight.runs[#torsoLight.runs+1]={tonumber(x),tonumber(y),tonumber(w),tonumber(h),torsoPalette[tonumber(c)]}\nend\n';
    const b=s.indexOf(endLoop,a);
    assert(a>0 && b>a);
    s=s.slice(0,a)+s.slice(b+endLoop.length);
    s=replaceOnce(s,'function E.observe(f,s,w,spec,bG,bd)\n',helper+' E.fullPose=fullPose\nfunction E.observe(f,s,w,spec,bG,bd)\n');
    s=replaceOnce(s,'local _,bs,height=aM(w,spec)\nlocal x,y=w.primary.x,bs-height*ac\n',
      `-- The chest core of both robot drawings: a fixed height above the floor (main #565).\nlocal x,y=w.primary.x,spec.floorY-${CORE_LIFT}\n`);
    s=replaceOnce(s,"b.formName=bj and'上半身'or'全身'\n",
      "local full,mirror=fullPose(w,c,spec)\nb.fullPose=full\nb.formName=full and'全身'or'上半身'\n");
    s=replaceOnce(s,
      "if bB=='upper' and C.shoukiWeeklyArt.upper.profiles.h32c16~=torsoLight then\nlocal original=C.shoukiWeeklyArt.upper\nlocal profiles=setmetatable({h32c16=torsoLight},{__index=original.profiles})\nC.shoukiWeeklyArt.upper=setmetatable({profiles=profiles},{__index=original})\nend\nC.drawFieldDisplayArt(S,C.shoukiWeeklyArt[bB],e.x-s.camera,bs,height,bG,bd,false)\nif bB=='upper' and bG=='rect' then\n",
      "-- The robot on the floor: a full-body cell at the shared scale, otherwise the upper body.\n"
      +"local art=full and C.shoukiWeeklyArt[full] or C.shoukiWeeklyArt.upper\n"
      +`local bH=full and(art.box and art.box[4]*${FULL_SCALE} or art.legacyHeight)or ${ART_HEIGHT}\n`
      +"C.drawFieldDisplayArt(S,art,e.x-s.camera,y,bH,bG,bd,mirror or false)\n"
      +"if bG~='rect' then C.nativeWeeklyPoseTiles[S.draws[#S.draws]]=art end\n"
      +"if not full and bG=='rect' then\n");
    s=replaceOnce(s,"if bB=='upper' then b.giantArms=drawGiantArms(S,s,w,c,spec,bd,am,U) end\n",
      "if not full then b.giantArms=drawGiantArms(S,s,w,c,spec,bd,am,U) end\n");
    assert(!s.includes('torsoLight'));
    return s;
  });
}
