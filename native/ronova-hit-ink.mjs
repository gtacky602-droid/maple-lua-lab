import assert from 'node:assert/strict';

// Ronova RN02/RN06/RN12 (main #512, 83b4d1c9). Hit timing, areas and life loss are unchanged.
// - RN02: the wave paints the box its hit test used on that tick (old->new sweep, .4U tall),
//   including the tick on which it reaches a wall.
// - RN06's verdict (first tick of its window) and RN12's timeout damage test only the owner's
//   state: the whole field is tinted on exactly those ticks; RN06 shows its pre-verdict floor
//   rail on [660, verdict).
// Both modules are in MapleLogic013. Packed names: N=sampleShots, I=objectives, d=rect,
// J=painter, k=floor, ap=ink, e=crimson, E=pink; verdictFloor keeps its name.
// The packed view paints rect opacity as opaque, so main's 12% field tint would cover the
// arena; it is drawn with signoraTint=.12 instead (the view's colorBlender, as the packed
// Signora tints already use).

function slice(source,name){
 const begin=`modules["${name}"]=function()`;
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0,name);
 const next=source.indexOf('modules["',low+begin.length);
 return [low,next<0?source.length:next];
}

export function installRonovaHitInk(source){
 {
  const [low,high]=slice(source,'stygian-ronova-moves');
  let s=source.slice(low,high);
  assert(!s.includes('waveFrame'),'already installed');
  function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
  once('local function N(s,r,c)\nlocal h=r.spec.arena\nc.boltFrame=nil\n','local function N(s,r,c)\nlocal h=r.spec.arena\nc.boltFrame=nil;c.waveFrame=nil\n');
  once("local ai=G.groundBox(r.spec,math.min(p.x,nx)-p.radius,math.max(p.x,nx)+p.radius,h.floor-.4*h.unit,h.floor)\n",
   "local ai=G.groundBox(r.spec,math.min(p.x,nx)-p.radius,math.max(p.x,nx)+p.radius,h.floor-.4*h.unit,h.floor)\n"
   +"c.waveFrame=c.waveFrame or{}\nc.waveFrame[#c.waveFrame+1]=ai\n");
  source=source.slice(0,low)+s+source.slice(high);
 }
 {
  const [low,high]=slice(source,'stygian-ronova-view');
  let s=source.slice(low,high);
  assert.equal(s.split("local ap,e,E,u,O,safe='#432036','#d44862','#ff91a8','#fff3dd','#ffd4ad','#cef2cc'\n").length,2);
  function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
  once("for _,p in ipairs(c.shots)do\nif p.kind=='wave'then\nd(p.x-p.radius,k-27,p.radius*2,25,ap,.88)\nd(p.x-p.radius,k-30,p.radius*2,4,E,.97)\nd(p.x-p.radius,k-7,p.radius*2,4,e)\nend\nend\n",
   "-- RN02's wave: paint the box the hit test used on this tick (the sweep from the old\n"
   +"-- to the new position, .4U tall), including the tick on which it reaches a wall.\n"
   +"for _,g in ipairs(c.waveFrame or{})do\nlocal w=g.right-g.left\nd(g.left,g.top,w,g.bottom-g.top,ap,.88)\nd(g.left,g.top,w,4,E,.97)\nd(g.left,g.bottom-4,w,4,e)\nend\n");
  once('local function I(d,s,r,c,p,v)\nif p.waived then return end\nlocal k=r.spec.arena.floor\n',
   'local function I(d,s,r,c,p,v)\nif p.waived then return end\nlocal k=r.spec.arena.floor\n'
   +"-- RN06's verdict (first tick of its window) and RN12's timeout damage test only the\n"
   +"-- owner's state, not a position: tint the whole field on exactly those ticks.\n"
   +"if c.key=='RN06'and not p.done or c.key=='RN12'and not p.arrived then\n"
   +"local w=c.data.active_windows[1]\n"
   +"local last=c.key=='RN06'and w[1] or w[2]-1\n"
   +"if c.key=='RN06'and c.t>=660 and c.t<w[1] then verdictFloor(d,r.spec,nil,c.t)end\n"
   // The packed view paints a rect's opacity as opaque; signoraTint blends it (colorBlender).
   +"-- The 12% tint goes through the view's blend (signoraTint), as the packed raster paints\n"
   +"-- opacity as opaque.\n"
   +"if c.t>=w[1] and c.t<=last then\nd(0,0,960,k,E,.12,true,nil,.12)\nd(0,k-8,960,4,E)\nend\n"
   +"end\n");
  // Optional 9th argument of the packed painter: a signoraTint for the view's blend.
  once("local function J(f,ae)\nreturn function(x,y,w,h,m,j,aq,ag)\nif w>0 and h>0 then\nf.draws[#f.draws+1]={kind='rect',x=x-ae,y=y,w=w,h=h,color=m,opacity=j,translucentFill=aq,rotation=ag}\n",
   "local function J(f,ae)\nreturn function(x,y,w,h,m,j,aq,ag,tint)\nif w>0 and h>0 then\nf.draws[#f.draws+1]={kind='rect',x=x-ae,y=y,w=w,h=h,color=m,opacity=j,translucentFill=aq,rotation=ag,signoraTint=tint}\n");
  source=source.slice(0,low)+s+source.slice(high);
 }
 return source;
}
