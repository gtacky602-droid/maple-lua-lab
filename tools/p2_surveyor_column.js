// Use the last screen available after the configured human reaction delay.
// The amber column is fixed at its first displayed position. Hold a direction
// until the old screen shows clear ground, then wait for the column to expire.
const seenColumn = screens[0];
if (seenColumn.tick <= elapsedTicks - reaction) {
  const view = seenColumn.view;
  const zone = Object.values(view.zones ?? {})[0];
  if (zone && (view.move === "TS01" || view.move === "TS02")) {
    const [first, second] = seenColumn.frame.actors;
    const actor = first.hp > 0 ? first : second;
    const identity = [view.move, seenColumn.tick - view.tick, actor.id].join("/");
    if (!columnCue || columnCue.identity !== identity) {
      const leftGoal = zone.left - 16, rightGoal = zone.right + 16;
      const left = leftGoal >= 20 && (rightGoal > 940 || actor.x - leftGoal <= rightGoal - actor.x);
      columnCue = {identity, move:view.move, firstScreen:seenColumn.tick, decision:elapsedTicks,
        actor:actor.id, goal:left ? leftGoal : rightGoal, left, press:null, arrives:null};
      columnLog.push(columnCue);
    }
    const inside = actor.x + 10 > zone.left && actor.x - 10 < zone.right;
    if (inside) {
      input = {left:columnCue.left, right:!columnCue.left};
      actions = actions.filter(key => key !== "jump" && key !== "dodge");
      // The preceding casts teach the two impact times. The current rectangle
      // supplies its position; the driver never reads the unpublished hit check.
      const impact = view.move === "TS01" ? 60 : 66;
      if (columnCue.press === null && !zone.active && view.tick + reaction + lag >= impact - 8 &&
          (actor.cd?.dodge ?? 0) <= 0) {
        actions.push("dodge");
        columnCue.press = elapsedTicks;
        columnCue.arrives = elapsedTicks + lag;
      }
    } else {
      // A delayed chase command could move the character back into a visible stripe.
      input = {...input, left:false, right:false};
    }
  } else {
    columnCue = null;
  }
}
