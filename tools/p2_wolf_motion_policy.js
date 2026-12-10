// The controller can see the boss name/pose and, once locked, the ice floor segment.
({boss, actor, interval, tick, firstSeen}) => {
  const t=boss.tick, move=boss.move, atk=boss.attack;
  if (!move || !atk || tick-firstSeen<interval || boss.recovery) return null;
  const danger = {WA01:[60,72],WA02:[72,84],WA03:[108,120],WA04:[84,108],WA05:[84,108]};
  function directionTo(x) { return {left:actor.x>x+7,right:actor.x<x-7}; }
  function outside(lo,hi) {
    const choices=[lo-32,hi+32].filter(x=>x>=20 && x<=940).sort((a,b)=>Math.abs(a-actor.x)-Math.abs(b-actor.x));
    return choices[0]??(actor.x<480?80:880);
  }
  if (danger[move]) {
    const [at,end]=danger[move];
    if(t>=end)return null;
    // Bank dodge until the predicted contact can fit within its invulnerability window.
    // Before the floor extent appears, a named attack can be anticipated without reading its future target.
    if(at-t>35 && atk.left==null)return {input:{attack:false},actions:[]};
    if(at-t>28 && atk.left!=null && (actor.x<atk.left-22 || actor.x>atk.right+22))return null;
    const lo=atk.left??boss.x-180, hi=atk.right??boss.x+180;
    if (actor.x<lo-24 || actor.x>hi+24) return {input:{attack:false},actions:[]};
    const walk=directionTo(outside(lo,hi));
    return {input:{...walk,attack:false},actions:t<=at && at-t<=23?["dodge"]:[]};
  }
  if (move==="WA06" && t<504) {
    const target=actor.x<480?130:830,walk=directionTo(target);
    const jump=actor.ground && actor.y>360 && Math.abs(actor.x-target)<100;
    return {input:{...walk,jump:true},actions:jump?["jump"]:[]};
  }
  if ((move==="WA07" || move==="WA08") && atk.startX!=null) {
    const behind=boss.x-(atk.finishX>atk.startX?1:-1)*60;
    if ((actor.x-atk.startX)*(atk.finishX-atk.startX)<0) return null;
    return {input:{...directionTo(behind),jump:true},actions:actor.ground?["jump"]:[]};
  }
  if (move==="WA09" && atk.points) {
    const points=Object.values(atk.points);
    if(points.every(x=>Math.abs(x-actor.x)>44) && actor.x>108 && actor.x<852)return null;
    const target=[120,220,340,480,620,740,840].filter(x=>points.every(p=>Math.abs(p-x)>44)).sort((a,b)=>Math.abs(a-actor.x)-Math.abs(b-actor.x))[0];
    return {input:{...directionTo(target)},actions:[]};
  }
  if (move==="WA10") {
    const lo=atk.origin-240,hi=atk.origin+240;
    if (actor.x<lo-12 || actor.x>hi+12 || actor.y<385) return null;
    return {input:{...directionTo(outside(lo,hi))},actions:t>=88 && t<104?["dodge"]:[]};
  }
  if(move==="WA11" && t>=52 && t<120) return {input:{jump:true},actions:actor.ground?["jump"]:[]};
  return null;
}
