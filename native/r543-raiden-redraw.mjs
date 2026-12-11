import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// The Raiden Shogun redrawn from the order-43 sheet (main #558) for the packed stage: nine
// naginata cells and the new sword-form idle ("normal", the order-43 idle with the naginata
// cleared). Heights follow main: every cell is drawn at its legacy height (bodyHeight 112 against
// the 112 px grid), so the idle is 116 px from head top to sole like Childe and the Signora.
// The new idle replaces the old one everywhere (art[775]); its records 2311-2313 are removed.
// glaivePose is main's function, unchanged. Hit timing, zones and damage are not touched.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
export const RAIDEN_POSES=['glaive-idle','glaive-ready','glaive-sweep','glaive-turn','glaive-spin','glaive-final','glaive-lower','glaive-break','glaive-rise'];
export const RAIDEN_OLD_NORMAL={art:775,profiles:[2311,2312,2313]};

export function raidenRedrawChunks(lab) {
  const files=Object.fromEntries(RAIDEN_POSES.map(p=>[camel(p),`raiden-weekly-${p}-sprites-v1.json`]));
  files.normal='raiden-weekly-normal-sprites-v1.json';
  return poseChunks(lab,'raidenRedrawPoseArt',files,-45101,{h32:false});
}

// MapleInit005: art[775] becomes the new idle, and the boss table gains the nine cells.
export function installRaidenRedrawReference(source) {
  const anchor='refs[513]={["armored"]=art[774],["normal"]=art[775]}\n';
  const cells=RAIDEN_POSES.map(p=>`["${p}"]=assert(ctx.raidenRedrawPoseArt.${camel(p)})`).join(',');
  return replaceOnce(source,anchor,replaceArtSlot(775,'ctx.raidenRedrawPoseArt.normal')
    +'refs[513]={["armored"]=art[774],["normal"]=art[775],'+cells+'}\n');
}

// MapleLogic010, modules["weekly-raiden"]: z=controller, U=armored, bE=art, H=rect, bl,al=mode,profile.
export function installRaidenRedrawController(source, canonical) {
  const start=' local function glaivePose(w,c)\n', stop=' controller.bodyPose=glaivePose\n';
  assert.equal(canonical.split(start).length,2);
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
  assert(helper.includes("'glaive-break'") && helper.includes("'glaive-idle'"));
  const tile=(art)=>`if bl~='rect' then C.nativeWeeklyPoseTiles[f.draws[#f.draws]]=${art} end\n`;
  return editModule(source,'weekly-raiden',module=>{
    let s=module;
    assert(!s.includes('glaivePose'));
    s=replaceOnce(s,'function z.observe(f,s,w,spec,bl,al)\n',helper+' z.bodyPose=glaivePose\nfunction z.observe(f,s,w,spec,bl,al)\n');
    s=replaceOnce(s,
      "local h=U and 166 or(stage=='collapse'and w.stageTick>=48 or c and c.downUntil)and 96 or 126\n",
      "-- Sword form: the 112 px body (96 kneeling) times the idle's legacy height over 112, as main.\n"
      +"local h=U and 166 or((stage=='collapse'and w.stageTick>=48 or c and c.downUntil)and 96 or 112)*C.raidenWeeklyArt.normal.legacyHeight/112\n");
    s=replaceOnce(s,
      "else\nC.drawTallerHumanArt(f,bE,e.x-s.camera,e.y,h,bl,al,e.dir<0)\nend\nif not U then\nlocal bq=w.weapon==1;local bb=e.x+e.dir*(h*.29)\nfor i=0,bq and 9 or 6 do\nH(bb-4+e.dir*i*3,e.y-h*C.tallerHumanHeight(.47)-i*(bq and 7 or 4),8,8,i>4 and P or dark)\nend\nend\n",
      "elseif w.weapon==1 then\n"
      +"-- Naginata cells (main #558): each at its legacy height, all facing right in the sheet; the\n"
      +"-- kneeling and rising cells carry the down, and the polearm is part of the cell.\n"
      +"local art=C.raidenWeeklyArt[glaivePose(w,c)]\n"
      +"C.drawTallerHumanArt(f,art,e.x-s.camera,e.y,art.legacyHeight,bl,al,e.dir<0)\n"
      +tile('art')
      +"else\nC.drawTallerHumanArt(f,bE,e.x-s.camera,e.y,h,bl,al,e.dir<0)\n"+tile('bE')
      +"end\nif not U and w.weapon~=1 then\n"
      +"-- The code sword at the new idle's right fist (heldArt grip 0.1243, 0.5608).\n"
      +"local bb=e.x+e.dir*(h*.1243)\nfor i=0,6 do\n"
      +"H(bb-4+e.dir*i*3,e.y-h*C.tallerHumanHeight(.5608)-i*4,8,8,i>4 and P or dark)\nend\nend\n");
    s=replaceOnce(s,"C.drawTallerHumanArt(f,bc,G.x-s.camera,y,106,bl,al,G.x>480,.58)\n",
      "-- The shades keep their old size relative to the body (106 of 126).\n"
      +"C.drawTallerHumanArt(f,bc,G.x-s.camera,y,bc.legacyHeight*106/126,bl,al,G.x>480,.58)\n"+tile('bc'));
    return s;
  });
}
