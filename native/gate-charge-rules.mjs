import assert from 'node:assert/strict';

// WT17/WT03 (PR #508): contact-only queen collision, retries from where the king stopped,
// half-open preparation before LOCK, and no WT03 charge without a reachable pawn.
// The packed module keeps its short local names and has no room to spare for module-level
// locals, so the helpers of weekly-gate.lua (chargeGoal, pawnReach) are written inline.
export function installGateChargeRules(source){
 const begin='modules["weekly-gate"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf('modules["',low+begin.length)<0);
 let s=source.slice(low);
 for(const added of ['WT03:replace','.home',',both)']) assert(!s.includes(added),added);
 // Packed names used below: G=fromU, aN=board, bh=clamp, an=log, ao=present, ag=chargeLock, aV=spec.charge.
 for(const known of [
  'local function bh(x,lo,hi)return math.max(lo,math.min(hi,x))end\n',
  'local function G(s,u)return s.board.left+s.board.unit*u end\n',
  'local function aN(s,x)return bh(x,s.board.left+13,s.board.right-13)end\n',
  '\nlocal function ao(s,party,a)\n'
 ]) assert.equal(s.split(known).length,2,known);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('c.pawns[i]={x=G(spec,u),next=90+i*44}','c.pawns[i]={x=G(spec,u),home=G(spec,u),next=90+i*44}');
 once('local function ag(w,spec,D)\nlocal aq=w.king.x\nlocal bP=spec.charge.rangeU*spec.board.unit\nD.origin=aq\nD.goal=math.max(aq,aN(spec,aq+bh(D.actor.x-aq,-bP,bP)))\n',
  'local function ag(w,spec,D,both)\nlocal aq=w.king.x\nlocal bP=spec.charge.rangeU*spec.board.unit\nD.origin=aq\nD.goal=aN(spec,aq+bh(D.actor.x-aq,-bP,bP))\nif not both then D.goal=math.max(aq,D.goal)end\n');
 once('if D.goal>=G(spec,c.move.lure_min_x_U)and w.queen.x>=lo and w.queen.x<=hi+aT then aa=w.queen end\n',
  'if w.queen.x>=lo and w.queen.x<=hi+aT then aa=w.queen end\n');
 once("if not c.run and c.t>=c.next then\nc.run=aC(s,c.t);w.king.x=G(spec,aV.kingStartU)\n",
  "if not c.run and c.t>=c.next then\n"
  +"local lo=G(spec,aV.kingStartU)\n"
  +"local hi=math.min(lo+aV.rangeU*spec.board.unit,aN(spec,spec.board.right))+spec.board.unit*.29\n"
  +"local route=false\n"
  +"for _,J in ipairs(c.pawns)do\nif not J.broken and J.x>=lo and J.x<=hi then route=true;break end\nend\n"
  +"if not route then\n"
  +"for _,J in ipairs(c.pawns)do\nif not J.broken then\nJ.x=bh(J.home,lo+spec.board.unit,hi)\nJ.attack=nil;J.next=math.max(J.next,c.t+aV.pawnWarn)\nend\nend\n"
  +"an(s,w,'WT03:replace',0,c.shield);c.next=c.t+50\nreturn\nend\n"
  +"c.run=aC(s,c.t);w.king.x=G(spec,aV.kingStartU)\n");
 once('if t<=aV.lock and not ao(s,D.party,D.actor)then\n','if t<aV.lock and not ao(s,D.party,D.actor)then\n');
 once('if c.t>c.move.last_retry_start_tick then return end\nw.king.x=G(spec,spec.charge.royalKingU)\nc.run=aC(s,c.t)\n',
  'if c.t>c.move.last_retry_start_tick then return end\nc.run=aC(s,c.t)\n');
 once('if t<=c.move.lock_offset and not ao(s,D.party,D.actor)then\n','if t<c.move.lock_offset and not ao(s,D.party,D.actor)then\n');
 once("ag(w,spec,D);an(s,w,'WT17:lock',D.actor.id,D.goal)","ag(w,spec,D,true);an(s,w,'WT17:lock',D.actor.id,D.goal)");
 return source.slice(0,low)+s;
}
