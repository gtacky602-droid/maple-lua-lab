// Assign an independent reaction delay at the first displayed move label.
// Waiting and recovery retain the previous delay. Combat randomness is untouched.
let reactionState = (seed ^ 0x41c64e6d) >>> 0;
let reaction = 24, lastCast = null, lastScreenDelay = 24;
const reactionCurve = [];
function screenDelay(view, tick) {
  if (!view.move || !Number.isFinite(view.tick)) return lastScreenDelay;
  const identity = view.move + "/" + (tick - view.tick);
  if (identity !== lastCast) {
    reactionState = (Math.imul(1664525, reactionState) + 1013904223) >>> 0;
    lastScreenDelay = [15, 18, 21, 24][reactionState >>> 30];
    lastCast = identity;
    reactionCurve.push({tick, move:view.move, castTick:view.tick, delay:lastScreenDelay});
  }
  return lastScreenDelay;
}
