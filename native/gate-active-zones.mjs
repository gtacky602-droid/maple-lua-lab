import assert from 'node:assert/strict';

// Gate remaining moves (main d8f48f2f): every zone M.damage tests on a tick is filled in the
// translucent attack colour #ff7a5244 on that tick (the landing rings of WT01/WT08/WT13/WT15
// keep their framed drawing). main also draws shots where they were tested (p.drawX); the
// packed module already draws them at that point (p.contactX), so that part is not repeated.
// weekly-gate and weekly-gate-moves are both in MapleLogic011.
// Packed names used below: J=zones of M.damage, A=rect, aP=tick.

function slice(source,name){
 const begin=`modules["${name}"]=function()`;
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0,name);
 const next=source.indexOf('modules["',low+begin.length);
 return [low,next<0?source.length:next];
}

export function installGateActiveZones(source){
 {
  const [low,high]=slice(source,'weekly-gate-moves');
  let s=source.slice(low,high);
  assert(!s.includes('activeZones'),'already installed');
  function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
  once('function M.damage(s,w,b,c,J,K,E,F,travelDir)\n',
   'function M.damage(s,w,b,c,J,K,E,F,travelDir)\n'
   +'if c then\nc.activeZones=c.activeZones or{}\nfor _,z in ipairs(J)do c.activeZones[#c.activeZones+1]=z end\nend\n');
  source=source.slice(0,low)+s+source.slice(high);
 }
 {
  const [low,high]=slice(source,'weekly-gate');
  let s=source.slice(low,high);
  assert(!s.includes('activeZones'),'already installed');
  function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
  once("local c=w.cast\nc.t=c.t+1\nw.phase=c.move.recovery and c.t>=c.move.recovery and'recover'or'warning'\n",
   "local c=w.cast\nc.t=c.t+1\nc.activeZones={}\nw.phase=c.move.recovery and c.t>=c.move.recovery and'recover'or'warning'\n");
  once('for i=-4,4 do A(c.whirl+i*10,y-13+math.abs(i),5,4,M.water,.69)end\nend\nend\nend\nreturn o\n',
   'for i=-4,4 do A(c.whirl+i*10,y-13+math.abs(i),5,4,M.water,.69)end\nend\nend\n'
   +"-- Every zone tested on this tick, in the translucent attack colour (framed landings keep their frame).\n"
   +"local framedLanding=c.key=='WT01'or c.key=='WT08'or c.key=='WT13'or c.key=='WT15'\n"
   +"if not framedLanding and c.activeZones then\n"
   +"for _,z in ipairs(c.activeZones)do\n"
   +"local left,right=math.max(0,z.lo),math.min(960,z.hi)\n"
   +"local top,bottom=math.max(0,z.y-z.h),math.min(540,z.y+5)\n"
   +"if right>left and bottom>top then A(left,top,right-left,bottom-top,'#ff7a5244')end\n"
   +"end\n"
   +"end\n"
   +'end\nreturn o\n');
  source=source.slice(0,low)+s+source.slice(high);
 }
 return source;
}
