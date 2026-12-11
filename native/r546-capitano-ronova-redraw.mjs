import assert from 'node:assert/strict';
import {poseChunks,editModule,replaceOnce,replaceArtSlot} from './weekly-pose-sheet.mjs';

// The Stygian Capitano (main #560, order-46 sheet) and Ronova (main #563, order-47 sheet), redrawn
// at six heads, left and right facing, for the packed stage. keyPose (and Capitano's blade ends)
// are main's, unchanged. Every scene draws a sheet cell at its legacy height; the old pictures go:
//  * Capitano: coat/battle become idle, strike becomes cleave (art[791]-art[796]; records
//    2359-2376 removed). The coded ice sword is no longer drawn (each cell holds its sword); its
//    small record (art[797]) stays for the gallery.
//  * Ronova: the idle becomes the new idle with the wings on her back (art[806], art[807]; records
//    2404-2409 removed); the separate wing layer is no longer drawn (art[808] stays for the gallery).
// Hit timing, zones and damage are not touched.

const camel=p=>p.replace(/-([a-z])/g,(_,x)=>x.toUpperCase());
const sided=(boss,kinds)=>Object.fromEntries(kinds.flatMap(k=>['left','right'].map(side=>[camel(k)+(side=='left'?'Left':'Right'),`${boss}-${k}-${side}-sprites-v1.json`])));
const table=(t,kinds)=>kinds.map(k=>`["${k}"]={["left"]=assert(ctx.${t}.${camel(k)}Left),["right"]=assert(ctx.${t}.${camel(k)}Right)}`).join(',');

export const CAPITANO_KINDS=['idle','cleave','upswing','dash','plant','raise','upright','level','stagger'];
export const RONOVA_KINDS=['idle','palm-down','sweep','floor-cut','point','open','close','float','kneel'];
export const OLD={capitano:[2359,2376],ronova:[2404,2409]};
const range=([a,b])=>Array.from({length:b-a+1},(_,i)=>a+i);
export const OLD_PROFILES={capitano:range(OLD.capitano),ronova:range(OLD.ronova)};

export const capitanoRedrawChunks=lab=>poseChunks(lab,'capitanoRedrawPoseArt',sided('capitano',CAPITANO_KINDS),-45501,{h32:false});
export const ronovaRedrawChunks=lab=>poseChunks(lab,'ronovaRedrawPoseArt',sided('ronova',RONOVA_KINDS),-45601,{h32:false});

// MapleInit006: refs[562] (Capitano) and refs[583] (Ronova) become the new tables.
export function installRedrawReference(source) {
  const cap=source.match(/\nrefs\[562\]=\{\["coat"\]=\{\["left"\]=art\[791\],\["right"\]=art\[792\]\},\["battle"\]=\{\["left"\]=art\[793\],\["right"\]=art\[794\]\},\["strike"\]=\{\["left"\]=art\[795\],\["right"\]=art\[796\]\},\["sword"\]=art\[797\],[^\n]*\n/);
  assert(cap);
  const C='ctx.capitanoRedrawPoseArt';
  let s=source.replace(cap[0],'\n'
    +replaceArtSlot(791,C+'.idleLeft')+replaceArtSlot(792,C+'.idleRight')
    +replaceArtSlot(793,C+'.idleLeft')+replaceArtSlot(794,C+'.idleRight')
    +replaceArtSlot(795,C+'.cleaveLeft')+replaceArtSlot(796,C+'.cleaveRight')
    +'refs[562]={'+table('capitanoRedrawPoseArt',CAPITANO_KINDS)+',["sword"]=art[797]}\n');
  const R='ctx.ronovaRedrawPoseArt';
  s=replaceOnce(s,'refs[583]={["left"]=art[806],["right"]=art[807],["wings"]=art[808]}\n',
    replaceArtSlot(806,R+'.idleLeft')+replaceArtSlot(807,R+'.idleRight')
    +'refs[583]={["left"]=art[806],["right"]=art[807],["wings"]=art[808],'+table('ronovaRedrawPoseArt',RONOVA_KINDS)+'}\n');
  return s;
}

const cut=(canonical,start,stop)=>{
  assert.equal(canonical.split(start).length,2,start);
  assert.equal(canonical.split(stop).length,2,stop);
  return canonical.slice(canonical.indexOf(start),canonical.indexOf(stop));
};

// Capitano, modules["stygian-capitano"] view: D=controller, g=run, k=spec, E=clear, Q=back, A=rect,
// ay=line, G=currentWindow, aB=art, ai=side, ar,S=mode,profile.
export function installCapitanoRedrawController(source, canonical) {
  const helper=cut(canonical,' local function keyPose(run,c,isClear,spec)\n',' local stageNames=');
  assert(helper.includes(' local blades={'));
  return editModule(source,'stygian-capitano',module=>{
    let s=module;
    assert(!s.includes('keyPose'));
    s=replaceOnce(s,"local X={'氷剣の騎士','深まる凛霜','一振りの誓い'}\n",helper+"local X={'氷剣の騎士','深まる凛霜','一振りの誓い'}\n");
    const a=s.indexOf('local aC,width=ab(c,E)\n');
    const endMark="A(x+b.dir*17-3,y-66,6,6,M.pale,.63+math.sin(c.t/12)*.12)\nend\nend\n";
    const b=s.indexOf(endMark,a);
    assert(a>0 && b>a && s.split('local aC,width=ab(c,E)\n').length===2);
    s=s.slice(0,a)
      +"-- Key poses (main #560): the drawn cell carries the lean, the crouch and its own ice sword, so no\n"
      +"-- coded sword is drawn; the white core and the guard's glow follow the drawn blade ends.\n"
      +"local kind=keyPose(g,c,E,k)\nlocal aN=aB[kind][ai]\nlocal ae=aN.legacyHeight\nv.pose=kind\n"
      +"local aD=c and c.data.dash and c.t>=c.data.dash[1] and c.t<c.data.dash[2]\n"
      +"if aD then\nfor i=2,1,-1 do\nlocal aa=#Q.draws+1\n"
      +"C.drawFieldDisplayArt(Q,aN,b.x-s.camera-b.dir*i*18,b.y,ae,ar,S,false,nil,nil,.10+i*.027)\n"
      +"for j=aa,#Q.draws do Q.draws[j].motionOnly=true end\nend\nend\n"
      +"local _,win=G(c)\n"
      +"C.drawFieldDisplayArt(Q,aN,b.x-s.camera,b.y,ae,ar,S,false)\n"
      +"if ar~='rect' then C.nativeWeeklyPoseTiles[Q.draws[#Q.draws]]=aN end\n"
      +"local bE=blades[kind]\n"
      +"local x0,y0,x1,y1=b.x+b.dir*bE[1],b.y-bE[2],b.x+b.dir*bE[3],b.y-bE[4]\n"
      +"if win and c.t<win[1]+2 then\nay(A,x0+(x1-x0)*.15,y0+(y1-y0)*.15,x1,y1,M.pale,3,.8)\nend\n"
      +"if c and c.key=='CP08'and c.t>=48 and c.t<120 then\nA(x1-3,y1+6,6,6,M.pale,.63+math.sin(c.t/12)*.12)\nend\n"
      +s.slice(b+endMark.length);
    assert(!s.includes('aB.sword') && !s.includes('aB.hands'));
    return s;
  });
}

// Ronova, modules["stygian-ronova-view"]: P=back, au=art, Q=side, am,L=mode,profile.
export function installRonovaRedrawController(source, canonical) {
  const helper=cut(canonical,' local function shotAt(c,t,length)\n',' return function(f,s,r,spec,mode,profile)\n');
  assert(helper.includes(' local function keyPose(r,c,down)') && !helper.includes('wingShift'));
  return editModule(source,'stygian-ronova-view',module=>{
    let s=module;
    assert(!s.includes('keyPose'));
    s=replaceOnce(s,'return function(f,s,r,W,am,L)\n',helper+'return function(f,s,r,W,am,L)\n');
    s=replaceOnce(s,"C.drawFieldDisplayArt(P,au.wings,b.x-s.camera,y-98,v.pose and 96 or 112,am,L,false,nil,nil,v.pose and .63 or nil)\nC.drawFieldDisplayArt(P,au[Q],b.x-s.camera,y,144,am,L,false)\n",
      "-- Key poses (main #563). The cells carry the red wings on her back, so the wing layer is not\n"
      +"-- drawn. down is main's settle after RN08/RN12 (1 at the defeat): the kneel is chosen from it.\n"
      +"local down=0\nif v.pose then\nlocal age=c.t-c.recover\nlocal span=math.max(65,c.stop-c.recover)\n"
      +"local stand=math.min(50,span*.38)\n"
      +"down=C.stygianEase((age+1)/18)*(1-C.stygianEase((age-span+stand)/stand))\n"
      +"elseif r.status=='clear'then down=1 end\n"
      +"local kind=keyPose(r,c,down)\nv.bodyPose=kind\nlocal body=au[kind][Q]\n"
      +"C.drawFieldDisplayArt(P,body,b.x-s.camera,y,body.legacyHeight,am,L,false)\n"
      +"if am~='rect' then C.nativeWeeklyPoseTiles[P.draws[#P.draws]]=body end\n");
    return s;
  });
}
