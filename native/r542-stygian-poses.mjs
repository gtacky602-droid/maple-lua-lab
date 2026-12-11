import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce} from './weekly-pose-sheet.mjs';

// Key poses of the Stygian Rerir (#549) and Ronova (#550) for the packed stage, left and right
// facing each. main keeps the idle pictures, so the packed idles stay. Each keyPose is copied from
// main's view unchanged; only the body draw of the packed view is replaced. h48c32 only (h32c16
// points at it). Hit timing, zones and damage are not touched.

const cut=(canonical,start,stop)=>{
  assert.equal(canonical.split(start).length,2,start);
  assert.equal(canonical.split(stop).length,2,stop);
  const a=canonical.indexOf(start), b=canonical.indexOf(stop);
  assert(b>a);
  return canonical.slice(a,b);
};
const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
const sided=(boss,kinds)=>Object.fromEntries(kinds.flatMap(k=>['left','right'].map(side=>[camel(k)+(side=='left'?'Left':'Right'),`${boss}-${k}-${side}-sprites-v1.json`])));
// art[kind][side], with idle pointing at the packed idles.
const reference=(source,anchor,table,kinds)=>{
  assert(anchor.endsWith('}\n'));
  const added=kinds.map(k=>`["${k}"]={left=assert(ctx.${table}.${camel(k)}Left),right=assert(ctx.${table}.${camel(k)}Right)}`).join(',');
  const idle=anchor.match(/\["left"\]=(art\[\d+\]),\["right"\]=(art\[\d+\])/);
  assert(idle);
  return replaceOnce(source,anchor,anchor.slice(0,-2)+`,["idle"]={left=${idle[1]},right=${idle[2]}},`+added+'}\n');
};

// ---- Rerir (MapleLogic013, modules["stygian-rerir-view"]): V=clear, ax=side, W=back, L=actionPose ----
export const RERIR_KINDS=['claw-raise','claw-strike','kick','lunge','spear','slam','orb'];
export const rerirPoseChunks=lab=>poseChunks(lab,'rerirStygianPoseArt',sided('rerir',RERIR_KINDS),-44901,{h32:false});
export const installRerirPoseReference=source=>reference(source,'refs[574]={["left"]=art[804],["right"]=art[805]}\n','rerirStygianPoseArt',RERIR_KINDS);
export function installRerirPoseController(source,canonical){
  const helper=cut(canonical,' local function strikeAt(c,t,length,from,to)\n',' local function actionPose(rect,b,c,stage)\n');
  return editModule(source,'stygian-rerir-view',module=>{
    let s=module;
    assert(!s.includes('keyPose'));
    s=replaceOnce(s,'return function(f,s,l,U,aw,ab)\n',helper+'return function(f,s,l,U,aw,ab)\n');
    // main #549: the drawn key pose replaces the code claw/spear overlay (actionPose) and is drawn
    // at its own legacy height (the idle grid is 144 px at 144 px).
    s=replaceOnce(s,"C.drawFieldDisplayArt(W,C.stygianRerirArt[ax],b.x-s.camera,b.y,144,aw,ab,false,nil,nil,ae)\nif not V then L(d,b,c,l.stage)end\n",
      "local kind=keyPose(c,V)\nlocal art=kind=='idle' and C.stygianRerirArt[ax] or C.stygianRerirArt[kind][ax]\n"
      +"C.drawFieldDisplayArt(W,art,b.x-s.camera,b.y,kind=='idle' and 144 or art.legacyHeight,aw,ab,false,nil,nil,ae)\n"
      +"if kind~='idle' and aw~='rect' then C.nativeWeeklyPoseTiles[W.draws[#W.draws]]=art end\n");
    return s;
  });
}

// ---- Ronova (MapleLogic013, modules["stygian-ronova-view"]): P=back, au=art, Q=side, am,L=mode,profile ----
export const RONOVA_KINDS=['palm-down','sweep','floor-cut','point','open','close','float'];
export const ronovaPoseChunks=lab=>poseChunks(lab,'ronovaStygianPoseArt',sided('ronova',RONOVA_KINDS),-45001,{h32:false});
export const installRonovaPoseReference=source=>reference(source,'refs[583]={["left"]=art[806],["right"]=art[807],["wings"]=art[808]}\n','ronovaStygianPoseArt',RONOVA_KINDS);
export function installRonovaPoseController(source,canonical){
  const helper=cut(canonical,' local function shotAt(c,t,length)\n',' return function(f,s,r,spec,mode,profile)\n');
  assert(helper.includes(' local wingShift='));
  return editModule(source,'stygian-ronova-view',module=>{
    let s=module;
    assert(!s.includes('keyPose'));
    s=replaceOnce(s,'return function(f,s,r,W,am,L)\n',helper+'return function(f,s,r,W,am,L)\n');
    // main #550: the body is the key pose at its legacy height; the wings move with the face.
    s=replaceOnce(s,"C.drawFieldDisplayArt(P,au.wings,b.x-s.camera,y-98,v.pose and 96 or 112,am,L,false,nil,nil,v.pose and .63 or nil)\nC.drawFieldDisplayArt(P,au[Q],b.x-s.camera,y,144,am,L,false)\n",
      "local kind=keyPose(r,c)\nlocal shift=wingShift[kind]\n"
      +"C.drawFieldDisplayArt(P,au.wings,b.x-s.camera+b.dir*shift[1],y+shift[2]-98,v.pose and 96 or 112,am,L,false,nil,nil,v.pose and .63 or nil)\n"
      +"local body=kind=='idle' and au[Q] or au[kind][Q]\n"
      +"C.drawFieldDisplayArt(P,body,b.x-s.camera,y,kind=='idle' and 144 or body.legacyHeight,am,L,false)\n"
      +"if kind~='idle' and am~='rect' then C.nativeWeeklyPoseTiles[P.draws[#P.draws]]=body end\n");
    return s;
  });
}
