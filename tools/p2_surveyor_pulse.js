// React once to the broad blue floor outline, then release the same normal jump key.
const low = Object.values(v.zones ?? {}).find(z => z.top >= 430 && z.right - z.left >= 650);
const pilot = a.hp > 0 ? a : ally;
const inLane = low && pilot.x > low.left - 10 && pilot.x < low.right + 10;
if (low && inLane && !low.active && !pulseCue) {
  pulseCue = {
    move:v.move, seen:elapsedTicks, by:pilot.id, press:null, arrival:null,
    due:elapsedTicks + Math.max(reaction, 44 - lag),
  };
  pulseLog.push(pulseCue);
}
if (pulseCue && !low) pulseCue=null;
if (low) {
  actions=actions.filter(key=>key !== "jump");
  input={...input,jump:false};
}
if (pulseCue && elapsedTicks >= pulseCue.due && inLane) {
  if (pulseCue.press===null && pilot.id===pulseCue.by && pilot.ground) {
    pulseCue.press=elapsedTicks;
    pulseCue.arrival=elapsedTicks+lag;
    actions.push("jump");
  }
  input.jump=pulseCue.press!==null;
}
