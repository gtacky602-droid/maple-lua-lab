import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// アペプ redrawn (main #566): form 1 from the order-53 sheet (head right), form 3 from the order-54
// sheet, for the packed stage under the 19.80 stage-save target. darkPose/primePose and held/strikes
// are main's functions; each cell stands on its lowest pixel at its form's scale (darkScale,
// primeScale), as in main, and form 3's strike carries main's vine to the end of the band.
// To fit, the five cells shown the shortest time are not stored and draw a near pose instead
// (SUBSTITUTE); main's pose name is still reported in weeklyBoss.pose. The old idles (art[778],
// art[779]; records 2320-2325) become dark-crawl and prime-ready. As in main, the dark WP03 dive
// resurfaces inside spec.darkSurface so its poses stay on screen.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
// Time on screen in one cycle, from darkPose/primePose: dark-surface WP03 t150-192 (42 ticks),
// dark-dive WP03 t0-48 before it goes under (48), dark-lie the exposure fall (52), dark-raise
// 30 ticks before each of WP02's four blows (120), prime-reach the wind-ups and WP14's rain.
export const SUBSTITUTE={'dark-surface':'dark-threat','dark-dive':'dark-crawl','dark-lie':'dark-crawl',
  'dark-raise':'dark-threat','prime-reach':'prime-ready'};
export const APEP_POSES=['dark-crawl','dark-threat','dark-charge','dark-sweep','dark-slam',
  'prime-ready','prime-revive','prime-spread','prime-strike','prime-sink','prime-wrap','prime-slump','prime-fall'];
export const APEP_OLD={profiles:[2320,2321,2322,2323,2324,2325]};
// main's spec (content/weekly-boss-spawns.json).
const SPEC={darkScale:1.263157894736842,primeScale:0.7272727272727273,darkSurface:[288,672],
  primeVine:{tip:[105.5,75.3],outline:'#0c0c0c',stem:'#3c5424',vein:'#54843c',leaf:'#cce43c'}};

export const apepRedrawChunks=lab=>poseChunks(lab,'apepRedrawPoseArt',
  Object.fromEntries(APEP_POSES.map(p=>[camel(p),`apep-weekly-${p}-sprites-v1.json`])),-45801,{h32:false});

export function installApepRedrawReference(source) {
  const T='ctx.apepRedrawPoseArt';
  const cells=APEP_POSES.map(p=>`["${p}"]=assert(${T}.${camel(p)})`).join(',');
  return replaceOnce(source,'refs[521]={["dark"]=art[778],["prime"]=art[779],["seed"]=art[193]}\n',
    replaceArtSlot(778,T+'.darkCrawl')+replaceArtSlot(779,T+'.primeReady')
    +'refs[521]={["dark"]=art[778],["prime"]=art[779],["seed"]=art[193],'+cells+'}\n');
}

// modules["weekly-apep"]: o=controller, an=aim, J=clamp, aA=shape, Q=backdrop, z=rect, aJ,Y=mode,profile.
export function installApepRedrawController(source, canonical) {
  const start=' local function held(c)\n', stop=' function controller.observe(f,s,w,spec,mode,profile)\n';
  assert.equal(canonical.split(start).length,2);
  const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
  assert(helper.includes('local function darkPose(c,stage)') && helper.includes('local function primePose(c,stage,t,spec,w)'));
  const sub='local apepSubstitute={'+Object.entries(SUBSTITUTE).map(([a,b])=>`["${a}"]="${b}"`).join(',')+'}\n';
  return editModule(source,'weekly-apep',module=>{
    let s=module;
    assert(!s.includes('darkPose'));
    s=replaceOnce(s,'c.target=J(a.x,168,792)\n',
      `c.target=J(a.x,168,792)\n-- The dark body resurfaces where its poses stay on screen (main #566, spec.darkSurface).\n`
      +`if c.id=='WP03'and w.stage=='dark'then c.target=J(a.x,${SPEC.darkSurface[0]},${SPEC.darkSurface[1]})end\n`);
    s=replaceOnce(s,'function o.observe(f,s,w,spec,aJ,Y)\n',
      helper+'-- Cells not stored in the packed stage draw a near pose (r548-apep-redraw.mjs).\n'+sub
      +'function o.observe(f,s,w,spec,aJ,Y)\n');
    s=replaceOnce(s,
      "local breath=not c and math.floor(2*math.sin(w.clock/20)) or 0\nlocal h=stage=='expose'and math.max(31,216-w.stageTick*3)or 216+breath\nC.drawFieldDisplayArt(Q,C.apepWeeklyArt.dark,e.x-s.camera,y,h,aJ,Y,e.dir>0)\n",
      "local name=darkPose(c,stage)\nlocal art=C.apepWeeklyArt[apepSubstitute[name] or name]\n"
      +`local h=art.box[4]*${SPEC.darkScale}\n`
      +"if stage=='expose'then h=h*math.max(31,216-w.stageTick*3)/216\n"
      +"elseif not c then h=h+math.floor(2*math.sin(w.clock/20)+.5)end\n"
      +"b.pose=name\n-- The form-1 sheet faces right.\n"
      +"C.drawFieldDisplayArt(Q,art,e.x-s.camera,y,h,aJ,Y,e.dir<0)\n"
      +"if aJ~='rect'then C.nativeWeeklyPoseTiles[Q.draws[#Q.draws]]=art end\n");
    const v=SPEC.primeVine;
    s=replaceOnce(s,
      "local breath=not c and math.floor(2*math.sin(w.clock/20)) or 0\nlocal h=stage=='weak'and 168 or stage=='rebirth'and math.min(248,64+w.stageTick)or 248+breath\nC.drawFieldDisplayArt(Q,C.apepWeeklyArt.prime,e.x-s.camera,y,h,aJ,Y,false)\n",
      "local name,mirror=primePose(c,stage,w.stageTick,spec,w)\nlocal art=C.apepWeeklyArt[apepSubstitute[name] or name]\n"
      +`local h=art.box[4]*${SPEC.primeScale}\n`
      +"if stage=='rebirth'then h=h*math.min(1,(64+w.stageTick)/248)\n"
      +"elseif stage=='prime'and not c then h=h+math.floor(2*math.sin(w.clock/20))end\n"
      +"b.pose=name\nC.drawFieldDisplayArt(Q,art,e.x-s.camera,y,h,aJ,Y,mirror or false)\n"
      +"if aJ~='rect'then C.nativeWeeklyPoseTiles[Q.draws[#Q.draws]]=art end\n"
      +"if name=='prime-strike'and c and c.id~='WP15'then\n"
      +"-- main's vine: from the strike's fins to the far end of the active band.\n"
      +"for i,win in ipairs(c.move.windows)do if c.t>=win[1] and c.t<win[2] then\n"
      +"local band,d=aA(spec,c,i),mirror and -1 or 1\n"
      +`local x1,y1=e.x+d*${v.tip[0]},y-${v.tip[1]}\n`
      +"local x2=J(d>0 and band.hi or band.lo,20,940)\nlocal y2=band.y-band.h/2\n"
      +"b.apepVine={x1=x1,y1=y1,x2=x2,y2=y2}\n"
      +"local n=math.max(1,math.ceil(math.abs(x2-x1)/6))\n"
      +"for pass=1,2 do for k=0,n do\nlocal u=k/n\n"
      +"local px,py=x1+(x2-x1)*u,y1+(y2-y1)*u-math.sin(math.pi*u)*18\nlocal r=math.floor(7-3*u+.5)\n"
      +`if pass==1 then z(px-r-1,py-r-1,2*r+2,2*r+2,'${v.outline}')\n`
      +`else\nz(px-r,py-r,2*r,2*r,'${v.stem}');z(px-r,py-r,2*r,1,'${v.vein}')\n`
      +"if k%5==3 then\nlocal side=(k%10==3)and -1 or 1\n"
      +`z(px-6,py+side*(r+1)-(side<0 and 7 or 0),13,7,'${v.outline}')\n`
      +`z(px-5,py+side*(r+2)-(side<0 and 6 or 0),11,5,'${v.leaf}')\n`
      +"end\nend\nend end\nend end\nend\n");
    return s;
  });
}
