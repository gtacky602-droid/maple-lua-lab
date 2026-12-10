// Use the same rectangles as the visible survey lines and both illuminated cleansing pads.
function surveyorMovement(boss, actor, attackSpot) {
  const warnings = Object.values(boss.zones ?? {});
  const occupied = warnings.filter(z => actor.y > z.top && actor.y - 50 < z.bottom);
  const broadFloor = warnings.find(z => z.top >= 430 && z.right - z.left >= 650);
  const activeMark = boss.marks?.[String(actor.id)];
  const pads = Object.values(boss.cleansePads ?? {});
  const goal = activeMark && pads.length
    ? [...pads].sort((a,b) => Math.abs(a - actor.x) - Math.abs(b - actor.x))[0]
    : attackSpot;
  if (broadFloor && actor.x > broadFloor.left - 10 && actor.x < broadFloor.right + 10) {
    // The low pulse crosses most of the floor. Time a normal jump from the first visible outline.
    const phase = boss.move === "TS07" && boss.tick > 150 ? 226 : (boss.move === "TS03" ? 64 : 66);
    return {goal:actor.x, jump: actor.ground && boss.tick >= phase - 27 && boss.tick <= phase - 5,
      hold: true, hint:"jump-low-pulse"};
  }
  if (!occupied.length) return {goal, jump:false, hint:activeMark ? "cleanse" : "attack"};
  const inside = (x,z) => x > z.left - 23 && x < z.right + 23;
  const safe = x => occupied.every(z => !inside(x,z));
  if (safe(actor.x)) return {goal:actor.x,jump:false,hint:"wait-outside-column"};
  const candidates = [48,912,...occupied.flatMap(z => [z.left - 44,z.right + 44])]
    .filter(x=>x>=35 && x<=925 && safe(x));
  const closest = candidates.sort((a,b) => Math.abs(a-actor.x) - Math.abs(b-actor.x))[0];
  return {goal:closest ?? actor.x, jump:false, hint:"leave-locked-column"};
}
