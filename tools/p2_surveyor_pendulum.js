// Two consecutive pendulum strikes. Only rectangles on the delayed screen
// enter this decision. Stay on safe ground until both attacks pass.
const pendulumScreen = screens[0];
if (pendulumScreen.tick <= elapsedTicks - reaction) {
  const {view, frame} = pendulumScreen;
  const [hero, companion] = frame.actors;
  const actor = hero.hp > 0 ? hero : companion;
  const zones = Object.values(view.zones ?? {});
  if (view.move === "TS05" && zones.length) {
    const key = [pendulumScreen.tick - view.tick, actor.id].join("/");
    if (swingPlan?.key !== key) {
      swingPlan = {key, heading:0, borders:"", event:null};
    }
    const borders = zones.map(z => [z.left,z.right,z.top].join(",")).join("/");
    const firstBorder = Math.min(...zones.map(z => z.left));
    const lastBorder = Math.max(...zones.map(z => z.right));
    const inside = zones.some(z => actor.x + 10 > z.left && actor.x - 10 < z.right);
    if (borders !== swingPlan.borders) {
      const left = firstBorder - 16, right = lastBorder + 16;
      swingPlan.heading = left >= 20 && (right > 940 || actor.x - left <= right - actor.x) ? -1 : 1;
      swingPlan.borders = borders;
      const event = {actor:actor.id, firstScreen:pendulumScreen.tick,
        decision:elapsedTicks, outlines:zones.map(z => [z.left,z.right,z.top]),
        heading:swingPlan.heading, firstWalk:null, firstArrival:null};
      swingPlan.event = event;
      swingLog.push(event);
    }
    // Keep ready attacks when already safe. The usual attack AI can move
    // back into a stripe, so limit only the two horizontal keys here.
    input = {...input, left:inside && swingPlan.heading < 0, right:inside && swingPlan.heading > 0};
    if (inside && swingPlan.event.firstWalk === null) {
      swingPlan.event.firstWalk = elapsedTicks;
      swingPlan.event.firstArrival = elapsedTicks + lag;
    }
  } else {
    swingPlan = null;
  }
}
