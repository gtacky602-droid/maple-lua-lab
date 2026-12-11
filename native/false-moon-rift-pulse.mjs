import assert from 'node:assert/strict';

// False Moon WM13 (main #510, 696ed20a): the pulse rings are the zones stepRift tests
// (.55U wide, 64 px tall at each rift point). They are outlined during the 36-tick tell,
// closed (top rail) on the pulse tick itself, and on the expiry tick when stepRift fired its
// last pulse before the cast ended. Hit timing and areas are unchanged.
// Packed names used below: bu=box, as=painter, E=rect, bi=next pulse tick.
export function installFalseMoonRiftPulse(source){
 const begin='modules["weekly-false-moon"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 assert(!s.includes('riftPulse'),'already installed');
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once("if Q then E(z.lo,z.y-z.h,z.hi-z.lo,2,z.color,.9)end\nend\nlocal bg={outer='外界',",
  "if Q then E(z.lo,z.y-z.h,z.hi-z.lo,2,z.color,.9)end\nend\n"
  +"-- WM13 pulse rings: the same zones stepRift tests, outlined during the tell and\n"
  +"-- closed (top rail) on the pulse tick itself.\n"
  +"local function riftPulse(E,spec,Q)\n"
  +"for _,u in ipairs(spec.rift.pointsU)do\n"
  +"bu(E,M.ring(M.x(spec,u),.55*spec.board.unit,spec.floorY,64,M.moon),Q)\n"
  +"end\n"
  +"end\n"
  +"local bg={outer='外界',");
 once('table.move(f.draws,1,#f.draws,#ax.draws+1,ax.draws);f.draws=ax.draws\nif not c then return end\n',
  'table.move(f.draws,1,#f.draws,#ax.draws+1,ax.draws);f.draws=ax.draws\n'
  +'if not c and w.lastRift==w.clock then\n'
  +'-- WM13 expired on this tick; stepRift fired its last pulse before the cast ended.\n'
  +'local m=spec.moves.WM13;local p=m.damage_pulses\n'
  +'if m.total>=p.first_tick and(m.total-p.first_tick)%p.period_ticks==0 then riftPulse(as(f,s),spec,true)end\n'
  +'end\n'
  +'if not c then return end\n');
 once('E(x-42,y-6,84,5,M.moon,bi-c.t<=p.tell_ticks and .95 or .42)\nend\n',
  'E(x-42,y-6,84,5,M.moon,bi-c.t<=p.tell_ticks and .95 or .42)\nend\n'
  +'if bi-c.t<=p.tell_ticks then riftPulse(E,spec,bi==c.t)end\n');
 return source.slice(0,low)+s+source.slice(high);
}
