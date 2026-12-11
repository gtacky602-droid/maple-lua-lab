import assert from 'node:assert/strict';

// The packed view rasterises a rect's `opacity` as opaque; only an 8-digit colour or
// `signoraTint` (the view's colorBlender, already used by the packed Signora tints) is blended.
// R529-R535 ported rects that main draws with opacity<1. This gives those exact rects the
// same value as signoraTint so they are blended as main intends. Each module's rect helper
// gets an optional trailing tint argument (nil everywhere else, so nothing else changes).
// Rects already in an 8-digit colour (Dvalin R530, Gate R536, the Andrius chevron R528) and
// the Ronova field tint (R534) are blended already and are not touched.

function slice(source,name){
 const begin=`modules["${name}"]=function()`;
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0,name);
 const next=source.indexOf('modules["',low+begin.length);
 return [low,next<0?source.length:next];
}
function edit(source,name,pairs){
 const [low,high]=slice(source,name);
 let s=source.slice(low,high);
 assert(!s.includes('-- R537 tint'),name+' already installed');
 for(const [a,b] of pairs){assert.equal(s.split(a).length,2,name+': '+a);s=s.replace(a,()=>b);}
 return source.slice(0,low)+s+source.slice(high);
}

// MapleLogic010: weekly-raiden (R529 weapon/WR06 outlines .91/.53), weekly-apep-defense (R531 spores .42).
export function installTranslucent010(source){
 source=edit(source,'weekly-raiden',[[
  "  local function paint(x,y,w,h,color,opacity)\n   f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=w,h=h,color=color,opacity=opacity}\n  end\n",
  "  -- R537 tint: the weapon and WR06 outlines (R529) are blended at their opacity.\n"
  +"  local function paint(x,y,w,h,color,opacity)\n   f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=w,h=h,color=color,opacity=opacity,signoraTint=not arm and opacity and opacity<1 and opacity or nil}\n  end\n"]]);
 source=edit(source,'weekly-apep-defense',[[
  "if p.actor or s.actorOwners then F(p.x-7,p.y-14,14,28,'#ffb27a',.42)end\n",
  "-- R537 tint: blended at .42.\nif p.actor or s.actorOwners then F(p.x-7,p.y-14,14,28,'#ffb27a',.42,.42)end\n"]]);
 return source;
}

// MapleLogic011: weekly-apep (R531 shots .42), weekly-narwhal (R532 shots .42),
// weekly-primal-fire (R533 orb box .42, ground patch .76).
export function installTranslucent011(source){
 source=edit(source,'weekly-apep',[
  ["local function z(x,y,aC,aL,G,ax)\nif aC>0 then H[#H+1]={kind='rect',x=x-s.camera,y=y,w=aC,h=aL,color=G,opacity=ax}end\nend\n",
   "-- R537 tint: optional blend for the rects that pass it.\nlocal function z(x,y,aC,aL,G,ax,tint)\nif aC>0 then H[#H+1]={kind='rect',x=x-s.camera,y=y,w=aC,h=aL,color=G,opacity=ax,signoraTint=tint}end\nend\n"],
  ['z(p.x-13,p.y-14,26,28,strike,.42)\n','z(p.x-13,p.y-14,26,28,strike,.42,.42)\n']]);
 source=edit(source,'weekly-narwhal',[
  ["local function T(x,y,W,aq,B,aU)\nif W>0 then f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=W,h=aq,color=B,opacity=aU}end\nend\n",
   "-- R537 tint: optional blend for the rects that pass it.\nlocal function T(x,y,W,aq,B,aU,tint)\nif W>0 then f.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=W,h=aq,color=B,opacity=aU,signoraTint=tint}end\nend\n"],
  ['T(p.drawX-p.radius+8,p.y-p.radius,2*p.radius-16,2*p.radius,strike,.42)\n','T(p.drawX-p.radius+8,p.y-p.radius,2*p.radius-16,2*p.radius,strike,.42,.42)\n']]);
 source=edit(source,'weekly-primal-fire',[
  ["local function aD(f,s)\nreturn function(x,y,aa,ab,K,P)\nif aa<=0 or ab<=0 then return end\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=aa,h=ab,color=K,opacity=P}\n",
   "-- R537 tint: optional blend for the rects that pass it.\nlocal function aD(f,s)\nreturn function(x,y,aa,ab,K,P,tint)\nif aa<=0 or ab<=0 then return end\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=aa,h=ab,color=K,opacity=P,signoraTint=tint}\n"],
  ["F(g.lo,g.y-g.h,g.hi-g.lo,g.h,g.color==A and'#613da0'or'#a74c34',.76)\n","F(g.lo,g.y-g.h,g.hi-g.lo,g.h,g.color==A and'#613da0'or'#a74c34',.76,.76)\n"],
  ['F(x-p.r,y-p.r,2*p.r,2*p.r+4,strikeColor,.42)\n','F(x-p.r,y-p.r,2*p.r,2*p.r+4,strikeColor,.42,.42)\n']]);
 return source;
}

// MapleLogic012: weekly-false-moon (R535 WM13 rings through box(): .62 tell, .9 top rail).
export function installTranslucent012(source){
 return edit(source,'weekly-false-moon',[
  ['local function as(f,s)\nreturn function(x,y,aY,aI,W,aR)\nif aY<=0 or aI<=0 then return end\nf.draws[#f.draws+1]={kind=\'rect\',x=x-s.camera,y=y,w=aY,h=aI,color=W,opacity=aR}\n',
   '-- R537 tint: optional blend for the rects that pass it.\nlocal function as(f,s)\nreturn function(x,y,aY,aI,W,aR,tint)\nif aY<=0 or aI<=0 then return end\nf.draws[#f.draws+1]={kind=\'rect\',x=x-s.camera,y=y,w=aY,h=aI,color=W,opacity=aR,signoraTint=tint}\n'],
  ['local function riftPulse(E,spec,Q)\nfor _,u in ipairs(spec.rift.pointsU)do\nbu(E,',
   'local function riftPulse(E,spec,Q)\nlocal function blended(x,y,w,h,m,o)E(x,y,w,h,m,o,o and o<1 and o or nil)end\nfor _,u in ipairs(spec.rift.pointsU)do\nbu(blended,']]);
}

// MapleLogic013: stygian-ronova-view (R534 wave .88/.97, RN06 pre-verdict rail .90).
export function installTranslucent013(source){
 return edit(source,'stygian-ronova-view',[
  ['d(g.left,g.top,w,g.bottom-g.top,ap,.88)\nd(g.left,g.top,w,4,E,.97)\n',
   '-- R537 tint: blended at their opacity.\nd(g.left,g.top,w,g.bottom-g.top,ap,.88,nil,nil,.88)\nd(g.left,g.top,w,4,E,.97,nil,nil,.97)\n'],
  ["if c.key=='RN06'and c.t>=660 and c.t<w[1] then verdictFloor(d,r.spec,nil,c.t)end\n",
   "if c.key=='RN06'and c.t>=660 and c.t<w[1] then verdictFloor(function(x,y,ww,h,m,j)d(x,y,ww,h,m,j,nil,nil,j and j<1 and j or nil)end,r.spec,nil,c.t)end\n"]]);
}
