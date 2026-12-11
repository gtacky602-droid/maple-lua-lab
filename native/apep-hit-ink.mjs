import assert from 'node:assert/strict';

// Apep (main #513, a1a66e5e): the attack colour #ffb27a is drawn only on ticks that test a hit,
// around exactly the tested area: bands, WP14 shots, seedling strikes, spores and the WP17 pulse.
// weekly-apep (MapleLogic011) and weekly-apep-defense (MapleLogic010) are separate scripts.

function moduleSlice(source,name){
 const begin=`modules["${name}"]=function()`;
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0,name);
 const next=source.indexOf('modules["',low+begin.length);
 return [low,next<0?source.length:next];
}

// Packed names in weekly-apep: z=rect(x,y,w,h,color,opacity), T=mint, ah=gold, y=floor.
export function installApepHitInk(source){
 const [low,high]=moduleSlice(source,'weekly-apep');
 let s=source.slice(low,high);
 assert(!s.includes('#ffb27a'),'already installed');
 assert.equal(s.split("local T,ah,shadow='#c2ecc2','#f4dd98','#534f3a'\n").length,2);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('for i=0,n do z(x1+(x2-x1)*i/n,y1+(y2-y1)*i/n,aW,aW,G)end\nend\nlocal y=spec.floorY\n',
  'for i=0,n do z(x1+(x2-x1)*i/n,y1+(y2-y1)*i/n,aW,aW,G)end\nend\nlocal y=spec.floorY\n'
  +"-- Attack colour: drawn only on ticks that test a hit, around exactly the tested area.\n"
  +"local strike='#ffb27a'\n"
  +"local function frame(x,top,width,height)\n"
  +"z(x,top,width,3,strike);z(x,top+height-3,width,3,strike)\n"
  +"z(x,top,3,height,strike);z(x+width-3,top,3,height,strike)\n"
  +"end\n");
 once("if on then z((a.lo+a.hi)/2-8,a.y-a.h,16,a.h,stage=='dark'and'#b7a786'or T,.70)end\n",
  "-- inside() accepts feet up to 5 px below the band line; that strip is above the floor only on a platform.\n"
  +"if on then z((a.lo+a.hi)/2-8,a.y-a.h,16,a.h,stage=='dark'and'#b7a786'or T,.70);frame(a.lo,a.y-a.h,a.hi-a.lo,a.h+(a.y<y and 5 or 0))end\n");
 once('z(p.x-10,p.y-4,16,7,T);z(p.x-3,p.y-8,8,16,ah)\n',
  '-- Body overlap test: |dx|<21 less the 8 px body half width, and 14 px above/below.\n'
  +'z(p.x-13,p.y-14,26,28,strike,.42)\n'
  +'z(p.x-10,p.y-4,16,7,T);z(p.x-3,p.y-8,8,16,ah)\n');
 once("if w.phase=='active'then\nlocal Z=15\n",
  "local t,pulse=w.wave.t-spec.moves.WP16.total,false\n"
  +"for _,window in ipairs(spec.moves.WP17.windows)do if t==window[1] then pulse=true end end\n"
  +"if pulse then\n"
  +"-- Only the first tick of each window tests the pulse. Outline the whole reachable\n"
  +"-- area (hero x20-940 with an 8 px body) and leave each dome box open.\n"
  +"local top=y-E.safeHeight\n"
  +"z(12,0,936,3,strike);z(12,0,3,y,strike);z(945,0,3,y,strike)\n"
  +"local edge=12\n"
  +"for _,x in ipairs(E.x)do\n"
  +"z(edge,y-3,x-E.safeHalf-edge,3,strike)\n"
  +"z(x-E.safeHalf-3,top-3,3,E.safeHeight+3,strike);z(x+E.safeHalf,top-3,3,E.safeHeight+3,strike)\n"
  +"z(x-E.safeHalf-3,top-3,2*E.safeHalf+6,3,strike)\n"
  +"edge=x+E.safeHalf\n"
  +"end\n"
  +"z(edge,y-3,948-edge,3,strike)\n"
  +"local Z=15\n");
 return source.slice(0,low)+s+source.slice(high);
}

// Packed names in weekly-apep-defense: X=strike, aa=present, b=spec, F=rect, y=floor.
export function installApepDefenseHitInk(source){
 const [low,high]=moduleSlice(source,'weekly-apep-defense');
 let s=source.slice(low,high);
 assert(!s.includes('strikes'),'already installed');
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('local d={t=0,progress=A.start,delta=0,units={},walls={},spores={},queue={},waves={},serial=0,\n',
  'local d={t=0,progress=A.start,delta=0,units={},walls={},spores={},queue={},waves={},serial=0,strikes={},\n');
 once('local function X(s,w,b,e,a,n)\nif aa(s,a)and E(a.x,e.x,76)and a.y>=b.floorY-76 then\n',
  'local function X(s,w,b,e,a,n)\n'
  +'-- Display only: the area tested on this tick, drawn in the attack colour by D.draw.\n'
  +'local d=w.defense\n'
  +'if d and aa(s,a)then d.strikes[#d.strikes+1]={x=e.x,at=d.t}end\n'
  +'if aa(s,a)and E(a.x,e.x,76)and a.y>=b.floorY-76 then\n');
 once('function D.step(s,w,b)\nlocal d=w.defense\nd.t=d.t+1\n',
  'function D.step(s,w,b)\nlocal d=w.defense\nd.t=d.t+1\n'
  +'for i=#d.strikes,1,-1 do if d.strikes[i].at<d.t then table.remove(d.strikes,i)end end\n');
 once("for _,p in ipairs(d.spores)do F(p.x-6,p.y-6,12,12,'#dded8d')end\n",
  "-- Attack colour: the strike area (+-76 px, 76 px tall) only on the tick it is tested, and the\n"
  +"-- spore's body-overlap box (|dx|<=15 less the 8 px body half width, 14 px above/below).\n"
  +"for _,hit in ipairs(d.strikes)do\n"
  +"if hit.at==d.t then\n"
  +"local l,top=hit.x-76,y-76\n"
  +"F(l,top,152,3,'#ffb27a');F(l,y-3,152,3,'#ffb27a')\n"
  +"F(l,top,3,76,'#ffb27a');F(l+149,top,3,76,'#ffb27a')\n"
  +"end\n"
  +"end\n"
  +"for _,p in ipairs(d.spores)do\n"
  +"-- Heart-bound spores only test heroes in co-op (sporeTarget).\n"
  +"if p.actor or s.actorOwners then F(p.x-7,p.y-14,14,28,'#ffb27a',.42)end\n"
  +"F(p.x-6,p.y-6,12,12,'#dded8d')\n"
  +"end\n");
 return source.slice(0,low)+s+source.slice(high);
}
