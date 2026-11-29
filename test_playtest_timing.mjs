import test from 'node:test';
import assert from 'node:assert/strict';
import { createPlaytestClock, readPlaytestTime } from './playtest-timing.js';

const town = { band: 1, node: 'mond-town', label: 'モンド・城門広場', activity: 'quest' };
const road = { band: 1, node: 'mond-road', label: 'モンド・南の街道', activity: 'travel' };
const port = { band: 20, node: 'liyue-harbor', label: '璃月港', activity: 'gear' };

test('elapsed wall time is attributed to the preceding stage and activity', () => {
  const clock = createPlaytestClock();
  clock.start(100, town);
  clock.observe(650, road);
  clock.observe(1040, { ...road, activity: 'combat' });
  clock.observe(1540, port);
  clock.observe(2040, null);
  clock.observe(4850, port);
  clock.pause(5160);

  const data = clock.report();
  assert.equal(data.elapsedMs, 2250);
  assert.deepEqual(data.totals, { travel: 390, combat: 500, quest: 550, gear: 810 });
  assert.deepEqual(data.segments.map(({ band, node }) => [band, node]),
    [[1, 'mond-town'], [1, 'mond-road'], [20, 'liyue-harbor']]);
  assert.equal(clock.running, false);
});

test('reload restores counts while paused and rejects duplicate or unsafe rows', () => {
  const clock = createPlaytestClock();
  clock.start(0, town);
  clock.observe(3000, town); // A suspended frame is beyond the maximum sample interval.
  clock.observe(3500, town);
  clock.observe(3490, port); // An older event cannot rewind the sample boundary.
  clock.pause(3800);

  const snapshot = clock.report();
  assert.equal(snapshot.elapsedMs, 800);
  const resumed = createPlaytestClock(readPlaytestTime(JSON.stringify(snapshot)));
  assert.deepEqual(resumed.report(), snapshot);
  resumed.observe(90000, town);
  assert.equal(resumed.elapsedMs, 800);
  resumed.start(90100, port);
  resumed.pause(90200);
  assert.equal(resumed.elapsedMs, 900);

  const row = snapshot.segments[0];
  assert.throws(() => readPlaytestTime(JSON.stringify({ ...snapshot, segments: [row, row] })));
  assert.throws(() => readPlaytestTime(JSON.stringify({ ...snapshot, segments:
    [{ ...row, milliseconds: { ...row.milliseconds, gear: -1 } }] })));
});
