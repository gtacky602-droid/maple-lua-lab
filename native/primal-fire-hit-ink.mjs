import assert from 'node:assert/strict';

// Primal Fire WG01-13/16/17 (main #516, 5b695ce0): orbs are drawn at the position tested this
// tick with an attack-colour box (#ffb27a) of the tested size; ground patches are as tall as
// their test and shown on the ticks tickGround tests them.
// Packed names used below: ax=tickGround, aF=tickShots, F=rect, A=violet, J=ember, T=weakKeys.
// The packed orb never had main's tail stroke; it keeps its own two rects.
export function installPrimalFireHitInk(source){
 const begin='modules["weekly-primal-fire"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 for(const added of ['testedGround','#ffb27a','p.tx']) assert(!s.includes(added),added);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once("local J,A,pale='#ffc17d','#bd9aff','#f5eaff'\n",
  "local J,A,pale='#ffc17d','#bd9aff','#f5eaff'\n"
  +"-- Attack colour: drawn only on ticks that test a hit, around exactly the tested area.\n"
  +"local strikeColor='#ffb27a'\n"
  +"-- Display only: the ground patches tickGround tested on the latest tick.\n"
  +"local testedGround=setmetatable({},{__mode='k'})\n");
 once('local function ax(s,w,spec)\nfor i=#w.ground,1,-1 do if w.clock>=w.ground[i].expires then table.remove(w.ground,i)end end\n',
  'local function ax(s,w,spec)\nfor i=#w.ground,1,-1 do if w.clock>=w.ground[i].expires then table.remove(w.ground,i)end end\n'
  +'testedGround[w]={table.unpack(w.ground)}\n');
 once('aO(s,w,spec,{z},p.seen,spec.damage.orb,c.key)\np.x=p.x+p.dx\n',
  'p.tx,p.ty=p.x,p.y\naO(s,w,spec,{z},p.seen,spec.damage.orb,c.key)\np.x=p.x+p.dx\n');
 once('w.cutPending=false;w.contactTick=nil;w.objects={};w.ground={};w.part=nil\nw.actors=T()\n',
  'w.cutPending=false;w.contactTick=nil;w.objects={};w.ground={};w.part=nil\nw.actors=T();testedGround[w]=nil\n');
 once('I(s,w);w.ground={};w.contactTick=nil;w.cast=nil;w.actors=T()\n',
  'I(s,w);w.ground={};w.contactTick=nil;w.cast=nil;w.actors=T();testedGround[w]=nil\n');
 once("for _,g in ipairs(w.ground)do\nF(g.lo,g.y-10,g.hi-g.lo,10,g.color==A and'#613da0'or'#a74c34',.76)\nfor x=g.lo+3,g.hi-5,10 do\nif g.color==A then F(x,g.y-13,4,2,A);F(x+2,g.y-15,2,2,A)\nelse F(x,g.y-13,3,5,J)end\nend\nv.ground[",
  "-- The patch is the tested area: feet within lo..hi and up to g.h above the floor, on the\n"
  +"-- ticks tickGround tested it (not the tick it is laid, still the tick a new card clears it).\n"
  +"for _,g in ipairs(testedGround[w] or{})do\nF(g.lo,g.y-g.h,g.hi-g.lo,g.h,g.color==A and'#613da0'or'#a74c34',.76)\nfor x=g.lo+3,g.hi-5,10 do\nif g.color==A then F(x,g.y-13,4,2,A);F(x+2,g.y-15,2,2,A)\nelse F(x,g.y-13,3,5,J)end\nend\nend\n"
  +"for _,g in ipairs(w.ground)do\nv.ground[");
 once('for _,p in ipairs(c.shots)do\nF(p.x-p.r,p.y-7,2*p.r,14,p.color);F(p.x-6,p.y-5,12,10,pale)\nend\n',
  'for _,p in ipairs(c.shots)do\n'
  +'-- Drawn where tickShots tested it this tick. The test compares the feet with a zone .57U\n'
  +'-- below the orb, so around the orb it is the body centre within +-r (and 4 px lower).\n'
  +'local x,y=p.tx or p.x,p.ty or p.y\n'
  +'F(x-p.r,y-p.r,2*p.r,2*p.r+4,strikeColor,.42)\n'
  +'F(x-p.r,y-7,2*p.r,14,p.color);F(x-6,y-5,12,10,pale)\nend\n');
 return source.slice(0,low)+s+source.slice(high);
}
