import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// 扉に通ずる対局 king and queen redrawn at about six heads (main #576): the order-55 king sheet and the
// order-56 queen sheet, nine cells each, for the packed stage under the 19.80 stage-save target.
// royalPose/kingStep/queenStep are main's functions (weekly-gate.lua). Each cell is drawn at its legacy
// height (art.legacyHeight here), the pose's height at the idle's scale (king 120 px, queen 116 px),
// standing on the sole line; the king's cells face right and the queen's face left. The old idles
// (art[785] king, art[786] queen; records 2341-2346) become king-ready and queen-ready.
// Cells listed in SUBSTITUTE are not stored and draw a near pose instead.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
export const KING_POSES=['ready','shoulder','slam','tackle','spin','leap','kneel','raise','recover'];
export const QUEEN_POSES=['ready','raise','throw','thrust','ground','spread','collapse','recover','low'];
export const SUBSTITUTE={};
export const GATE_POSES=[...KING_POSES.map(p=>'king-'+p),...QUEEN_POSES.map(p=>'queen-'+p)]
  .filter(p=>!(p in SUBSTITUTE));
export const GATE_OLD={king:785,queen:786,profiles:[2341,2342,2343,2344,2345,2346]};

export const gateRoyalChunks=lab=>poseChunks(lab,'gateRoyalPoseArt',
  Object.fromEntries(GATE_POSES.map(p=>{const [who,pose]=p.split('-');return [camel(p),`gate-${who}-weekly-${pose}-sprites-v2.json`];})),
  -46001,{h32:false});

export function installGateRoyalReference(source) {
  const T='ctx.gateRoyalPoseArt';
  const cells=GATE_POSES.map(p=>`["${p}"]=assert(${T}.${camel(p)})`).join(',');
  return replaceOnce(source,'refs[535]={["king"]=art[785],["queen"]=art[786]}\n',
    replaceArtSlot(785,T+'.kingReady')+replaceArtSlot(786,T+'.queenReady')
    +'refs[535]={["king"]=art[785],["queen"]=art[786],'+cells+'}\n');
}

// main's royal pose helpers without comment lines and indentation (Lua, no long strings in them).
function royalHelpers(canonical) {
  const start=' local function side(from,to,fallback)\n', stop=' local titles={king=';
  assert.equal(canonical.split(start).length,2);
  assert.equal(canonical.split(stop).length,2);
  let helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
  for (const fn of ['local function kingStep(w,c,t)','local function queenStep(w,c,t)','local function royalPose(w,c,e,kind,eSplit,k,q)'])
    assert(helper.includes(fn),fn);
  assert(!helper.includes('[['));
  helper=helper.split('\n').map(l=>l.trim()).filter(l=>l&&!l.startsWith('--')).join('\n')+'\n';
  return replaceOnce(helper,'controller.royalPose=royalPose\n','o.royalPose=royalPose\n');
}

// modules["weekly-gate"]: o=controller, aX=back layer, aj=eSplit, aH=drawnRoyal, az=kind, aF,bf=mode,profile.
export function installGateRoyalController(source, canonical) {
  const sub='local gateSubstitute={'+Object.entries(SUBSTITUTE).map(([a,b])=>`["${a}"]="${b}"`).join(',')+'}\n';
  return editModule(source,'weekly-gate',module=>{
    let s=module;
    assert(!s.includes('royalPose'));
    // main records the WT19 transfer for the 38-tick recovery stance after a revive (draw only).
    s=replaceOnce(s,"an(s,w,'WT19:transfer',0,n)\n",
      "an(s,w,'WT19:transfer',0,n)\nw.transferResult={amount=n,to=K==w.king and'king'or'queen',untilTick=w.clock+120}\n");
    s=replaceOnce(s,"local bv={king='駒王',queen='女王駒',finish='駒王・終手',royal='王族二体'}\n",
      '-- Royal key poses (main #576, r549-gate-royal-redraw.mjs).\nlocal function ease(t)return C.stygianEase(t)end\n'
      +royalHelpers(canonical)+sub
      +"local bv={king='駒王',queen='女王駒',finish='駒王・終手',royal='王族二体'}\n");
    s=replaceOnce(s,
      "local bM=w.phase=='exposure'or e.hp<=0 and not aj\nif aH then\nlocal as=(e==k and 150 or 158)-(bM and 18 or 0)\n"
      +"C.drawFieldDisplayArt(aX,C.gateWeeklyArt[az],x-s.camera,e.y,as,aF,bf,\n"
      +"(e==k and(e.dir or 1)<0)or(e==q and(e.dir or -1)>0),nil,nil,bM and e.hp<=0 and .36 or 1)\n",
      "if aH then\nlocal pose,facing,opacity=royalPose(w,c,e,az,aj,k,q)\nlocal name=az..'-'..pose\n"
      +"local art=C.gateWeeklyArt[gateSubstitute[name] or name]\n"
      +"C.drawFieldDisplayArt(aX,art,x-s.camera,e.y,art.legacyHeight,aF,bf,e==k and facing<0 or e==q and facing>0,nil,nil,opacity)\n"
      +"if aF~='rect'then C.nativeWeeklyPoseTiles[aX.draws[#aX.draws]]=art end\n");
    return s;
  });
}
