import assert from 'node:assert/strict';

// Narwhal (main #514, 904cea24): the attack colour #ffb27a is drawn only on ticks that test a
// hit, around exactly the tested area: bands (a platform band includes the 5 px under its line)
// and projectiles (body-overlap box). The WV01 side strips are the tested 89..152 px.
// Packed names used below: T=rect(x,y,w,h,color,opacity), S=band, ak=warning, z=its box.
export function installNarwhalHitInk(source){
 const begin='modules["weekly-narwhal"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 assert(!s.includes('#ffb27a'),'already installed');
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('for _,bz in ipairs({-1,1})do bi[#bi+1]={b=S(c.goal+bz*120,31,spec.floorY,96),at=bf[1]}end\n',
  '-- The middle (|dx|<89) is skipped by the hit test, so the two strips are 89..152 px from the goal.\n'
  +'for _,bz in ipairs({-1,1})do bi[#bi+1]={b=S(c.goal+bz*120.5,31.5,spec.floorY,96),at=bf[1]}end\n');
 once('v.warnings={}\nfor _,ak in ipairs(aj(spec,c))do\n',
  "v.warnings={}\n-- Attack colour: drawn only on ticks that test a hit, around exactly the tested area.\nlocal strike='#ffb27a'\nfor _,ak in ipairs(aj(spec,c))do\n");
 once('if ak.at<=c.t then T((z.lo+z.hi)/2-6,z.y-z.h,12,z.h,B,.68)end\n',
  'if ak.at<=c.t then\nT((z.lo+z.hi)/2-6,z.y-z.h,12,z.h,B,.68)\n'
  +'-- The tested band, only on ticks that test it. inside() accepts feet up to 5 px below the\n'
  +'-- line, which is above the floor only for a platform band.\n'
  +'local top,height=z.y-z.h,z.h+(z.y<spec.floorY and 5 or 0)\n'
  +'T(z.lo,top,z.hi-z.lo,3,strike);T(z.lo,top+height-3,z.hi-z.lo,3,strike)\n'
  +'T(z.lo,top,3,height,strike);T(z.hi-3,top,3,height,strike)\n'
  +'end\n');
 once("if c and c.shots then for _,p in ipairs(c.shots)do\nT(p.drawX-p.radius,p.y-7,",
  "if c and c.shots then for _,p in ipairs(c.shots)do\n"
  +"-- Body overlap test: |dx|<radius less the 8 px body half width, radius above/below.\n"
  +"T(p.drawX-p.radius+8,p.y-p.radius,2*p.radius-16,2*p.radius,strike,.42)\n"
  +"T(p.drawX-p.radius,p.y-7,");
 return source.slice(0,low)+s+source.slice(high);
}
