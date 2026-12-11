import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// The Knave redrawn (main #561) for the packed stage: the first form's nine single-scythe cells
// (order-48 sheet, v2) and the second form "血の色の宴" with one great scythe and the flame wings
// (order-49 sheet). main dropped the old single/double idles; here art[782] and art[783] become
// scythe-ready and feast-ready (the first frame replaces the reference art), and their records
// 2332-2337 are removed. singlePose/doublePose are main's functions, unchanged; every cell is drawn
// at its legacy height (bodyHeight 112 against the 112 px grid). Hit timing, zones and damage,
// and the code's blades are not touched.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
export const KNAVE_SINGLE=['scythe-ready','scythe-sweep','scythe-turn','scythe-hook','scythe-reap','scythe-throw','scythe-lean','scythe-declare','scythe-kneel'];
export const KNAVE_DOUBLE=['feast-ready','feast-sweep','feast-return','feast-spin','feast-down','feast-open','feast-kick','feast-raise','feast-kneel'];
export const KNAVE_OLD={single:782,double:783,profiles:[2332,2333,2334,2335,2336,2337]};

export function knaveRedrawChunks(lab) {
  const files=Object.fromEntries([
    ...KNAVE_SINGLE.map(p=>[camel(p),`knave-weekly-${p}-sprites-v2.json`]),
    ...KNAVE_DOUBLE.map(p=>[camel(p),`knave-double-weekly-${p}-sprites-v2.json`])]);
  return poseChunks(lab,'knaveRedrawPoseArt',files,-45201,{h32:false});
}

// MapleInit005: the old idles become the first frames; the boss table gains the eighteen cells.
export function installKnaveRedrawReference(source) {
  const anchor='refs[527]={["single"]=art[782],["double"]=art[783]}\n';
  const cells=[...KNAVE_SINGLE,...KNAVE_DOUBLE].map(p=>`["${p}"]=assert(ctx.knaveRedrawPoseArt.${camel(p)})`).join(',');
  return replaceOnce(source,anchor,
    replaceArtSlot(782,'ctx.knaveRedrawPoseArt.scytheReady')+replaceArtSlot(783,'ctx.knaveRedrawPoseArt.feastReady')
    +'refs[527]={["single"]=art[782],["double"]=art[783],'+cells+'}\n');
}

// MapleLogic011, modules["weekly-knave"]: m=controller, aC=back layer, aL=double, K=height, bs,aM=mode,profile.
export function installKnaveRedrawController(source, canonical) {
  const start=' local function doubleStep(id,t,c)\n', stop=' controller.singlePose=singlePose\n';
  assert.equal(canonical.split(start).length,2);
  assert.equal(canonical.split(stop).length,2);
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop))
    .replace(' controller.doublePose=doublePose\n','');
  assert(!helper.includes('controller.'));
  return editModule(source,'weekly-knave',module=>{
    let s=module;
    assert(!s.includes('singlePose') && !s.includes('doublePose'));
    const observe='function m.observe(f,s,w,spec,bs,aM)\n';
    s=replaceOnce(s,observe,helper+' m.singlePose=singlePose\n m.doublePose=doublePose\n'+observe);
    s=replaceOnce(s,"local K=aL and 136 or 112\nif w.phase=='exposure'then K=K-13 end\n",
      "-- The sheet pose carries the scythe, the wings and the stance (main #561): each cell at its\n"
      +"-- legacy height, no exposure or kneel shrink on top; a second-form sweep behind is mirrored.\n"
      +"local pose,mirror\nif aL then pose,mirror=doublePose(c) else pose=singlePose(c) end\n"
      +"local art=C.knaveWeeklyArt[pose]\nlocal K=art.legacyHeight\nb.pose=pose\n");
    s=replaceOnce(s,"C.drawTallerHumanArt(aC,C.knaveWeeklyArt[aL and'double'or'single'],e.x-s.camera,e.y,K,bs,aM,e.dir<0)\n",
      "C.drawTallerHumanArt(aC,art,e.x-s.camera,e.y,K,bs,aM,(e.dir<0)~=(mirror or false))\n"
      +"if bs~='rect' then C.nativeWeeklyPoseTiles[aC.draws[#aC.draws]]=art end\n");
    return s;
  });
}
