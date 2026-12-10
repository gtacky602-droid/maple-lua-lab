import assert from 'node:assert/strict';

// WK18 (PR #506): the descent point fixed at t90 is committed again at t270.
// The packed module keeps its short local names, so each edit targets one exact packed line.
export function installKnaveDescentLock(source){
 const begin='modules["weekly-knave"]=function()', next='modules["weekly-primal-fire"]=function()';
 const low=source.indexOf(begin),high=source.indexOf(next,low);
 assert(low>=0 && high>low);
 let s=source.slice(low,high);
 for(const added of ['c.landing','lockAt','descentLock','WK18:lock']) assert(!s.includes(added),added);
 // bx is the packed name of the room-wide log; P is the single-party one.
 assert.equal(s.split("\nlocal function bx(s,w,key,Y,ax)\nlocal bf=s.coopWorld or(s.coop and s.coop.weeklySlot==w and s.coop)\nif not bf then P(s,w,key,Y,ax);return end\n").length,2);
 assert.equal(s.split("local aR,aa,dark='#ff6575','#ffe5dc','#671e39'").length,2);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once("if c.key=='WK18'and c.t==270 then return end \n",
  "if c.key=='WK18'and c.t==270 then\nc.landing=c.target;bx(s,w,'WK18:lock',0,c.landing);return\nend\n");
 once("elseif key=='WK18'then\nlocal L=c.target\n","elseif key=='WK18'then\nlocal L=i>=3 and c.landing or c.target\n");
 once("b.at=be[1];bo[#bo+1]=b\n","b.at=be[1];bo[#bo+1]=b\nif c.key=='WK18'and i==3 then b.lockAt=270 end\n");
 once("airborne=c and c.key=='WK18'and e.invulnerable}",
  "airborne=c and c.key=='WK18'and e.invulnerable,\ndescentLock=c and c.key=='WK18'and c.landing or nil}");
 once("if c.t>=z.at then O(z.lo,z.y-z.height,z.hi-z.lo,3,aa)end\n",
  "if c.t>=z.at then O(z.lo,z.y-z.height,z.hi-z.lo,3,aa)\nelseif z.lockAt and c.t>=z.lockAt then\nO(z.lo,top,6,3,aa,.9);O(z.hi-6,top,6,3,aa,.9)\nend\n");
 return source.slice(0,low)+s+source.slice(high);
}
