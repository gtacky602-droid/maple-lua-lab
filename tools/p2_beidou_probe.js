// Diagnostic controller on the same public Web observations as the original policy.
({mode, phase, area, card, actor, tick, firstSeen, elapsed, arena, impact}) => {
  if (mode === "stock") return null;
  if (phase === "guard" && mode === "wait-walk") return {input:{attack:false},actions:[]};
  if (!area || !["tell","strike"].includes(phase) || elapsed-firstSeen<12) return null;
  const x=actor.x;
  const safe=[area.left-22,area.right+22].filter(v=>v>=arena.left && v<=arena.right);
  safe.sort((u,v)=>Math.abs(u-x)-Math.abs(v-x));
  if (mode === "bait-jump" && ["wake","sweep","quiet"].includes(card)) {
    const lead=impact[card]-tick;
    // A normal jump clears a 54–70px ground wave. Keep position for the next punish window.
    const actions=phase==="tell" && lead>=12 && lead<=30 && actor.ground ? ["jump"]:[];
    return {input:{attack:false},actions};
  }
  if (!safe.length) return null;
  if (x<area.left-12 || x>area.right+12) return {input:{attack:false},actions:[]};
  const dir=Math.sign(safe[0]-x);
  return {input:{left:dir<0,right:dir>0,attack:false},actions:[]};
}
