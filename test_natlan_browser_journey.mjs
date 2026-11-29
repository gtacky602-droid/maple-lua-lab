import assert from 'node:assert/strict';
import {runBrowserCampaign} from './tools/browser_campaign_test.mjs';

const hub = 'natlan-hub';
const summit = 'natlan-flag-summit';
const meet = 'natlan-duel-entry';
const output = process.env.LAB_TEST_OUTPUT || 'work/natlan-browser-journey';
const stopBeforeHunting = process.env.LAB_NATLAN_CHAPTER_ONLY === '1';

async function playNatlanChapter(context) {
 const {page, drive, frame, focus, key, hold, wait, cross, collect, quest, shot, data} = context;
 const {walk, changeHeight, count, actor} = drive;
 const flag = 'natlan-ridge-flag';
 const trials = 'natlan-two-trials';
 const duel = 'natlan-sunset-duel';

 async function ground(y) {
  await wait(y => {
   const f = window.lab.frame, a = f.actors[f.active - 1];
   return a.ground && (y === undefined || a.y === y);
  }, y);
 }

 async function point(x, y = 480) {
  await walk(x);
  await ground();
  await focus();
  await changeHeight(y);
  await ground(y);
 }

 async function inspect(id, n, x, y = 480, label) {
  await point(x, y);
  await collect(x, label);
  if (n !== undefined) await count(id, n);
 }

 async function autoUntil(predicate, arg, timeout = 40000) {
  if (!(await frame()).auto) await page.locator('#auto').click();
  await wait(() => window.lab.frame.auto);
  try {
   await wait(predicate, arg, timeout);
  } finally {
   await page.locator('#auto').click();
   await wait(() => !window.lab.frame.auto);
  }
 }

 async function jumpForward(x, y) {
  const from = (await actor()).x;
  assert.ok(x > from, `Expected a forward jump from ${from} to ${x}`);
  await focus();
  await hold('Space', async () => {
   await hold('KeyD', () => wait(x => {
    const f = window.lab.frame;
    return f.actors[f.active - 1].x >= x - 8;
   }, x));
   await ground(y);
  });
 }

 const pathCount = (path, n) => wait(({id, path, n}) =>
  window.lab.frame.story.quests[id]?.pathProgress?.[path]?.count === n, {id: trials, path, n});

 await quest(flag, async () => {
  const staging = 'natlan-flag-staging';
  const slope = 'natlan-flag-slope';
  const cleft = 'natlan-flag-cleft';
  await cross(staging);
  await inspect(flag, 1, 382);
  await cross(slope);
  await inspect(flag, 2, 445);
  await point(844, 391);
  await inspect(flag, 3, 1445, 391);
  await cross(cleft);
  await point(750, 391);
  await key('KeyG');
  await wait(() => window.lab.frame.storyFlagLowering?.progress > 0.22);
  await shot('flag-lowering');
  await count(flag, 4);
  assert.ok((await frame()).platforms.some(p => p.raceBridge));
  await cross(summit);
  await inspect(flag, 5, 1105, 390);
  await cross(hub);
 });

 await quest(trials, async () => {
  const river = 'natlan-river-float-run';
  const bend = 'natlan-river-turn-basin';
  const steps = 'natlan-high-trial-steps';
  const field = 'natlan-high-trial-field';
  const waterClear = n => autoUntil(({id, n}) =>
   window.lab.frame.story.quests[id]?.pathProgress.water.count >= n, {id: trials, n});
  const highGuard = spawn => autoUntil(({id, spawn}) => {
   const high = window.lab.frame.story.quests[id]?.pathProgress.high;
   return high?.count >= 3 || high?.sweep?.[spawn];
  }, {id: trials, spawn});

  await cross(summit);
  await inspect(trials, 1, 795, 390);
  await cross(river);
  await inspect(trials, undefined, 252);
  await pathCount('water', 1);
  await walk(388);
  await wait(() => {
   const deck = window.lab.frame.storyRiverDecks?.[0];
   return deck?.x === 340 && deck.dockSeconds > 1.25;
  });
  await point(388, 430);
  const boarded = (await actor()).x;
  await wait(boarded => {
   const f = window.lab.frame, a = f.actors[f.active - 1];
   return a.x > boarded + 120 && a.ground;
  }, boarded);
  await shot('river-raft');
  await wait(() => window.lab.frame.storyRiverDecks[0].x === 914);
  await jumpForward(1105, 480);
  await waterClear(2);
  await cross(bend);
  await walk(396);
  await jumpForward(478, 411);
  await jumpForward(646, 390);
  await walk(852);
  await ground(411);
  await wait(() => {
   const deck = window.lab.frame.storyRiverDecks?.[0];
   return deck?.direction === 1 && deck.x > 785 && deck.x < 805;
  });
  await walk(906);
  await ground(435);
  await wait(() => window.lab.frame.storyRiverDecks[0].x === 1070);
  await jumpForward(1240, 480);
  await waterClear(3);
  await inspect(trials, undefined, 1480);
  await pathCount('water', 4);

  await cross(summit);
  await cross(steps);
  await inspect(trials, undefined, 522, 391);
  await pathCount('high', 1);
  await point(900, 302);
  await inspect(trials, undefined, 1044, 302);
  await pathCount('high', 2);
  await cross(field);
  await walk(303);
  await highGuard('natlan-high-mark-1');
  await point(577, 390);
  await highGuard('natlan-high-mark-2');
  await point(715, 300);
  await walk(938);
  await highGuard('natlan-high-mark-3');
  await pathCount('high', 3);
  await inspect(trials, undefined, 1534, 390);
  await pathCount('high', 4);
  await count(trials, 2);
  await cross(summit, meet);
  await inspect(trials, 3, 431);
  await inspect(trials, 4, 847, 390);
  await shot('duel-match-card');
  await cross(hub);
  data.natlanTrialPaths = {water: 4, high: 4};
 });

 await quest(duel, async () => {
  await cross(meet);
  await inspect(duel, 1, 418);
  await cross('natlan-sunset-review');
  await inspect(duel, 2, 801, 390);
  await cross('natlan-sunset-arena');
  await wait(() => window.lab.frame.storyDuel?.phase === 'warning');
  await shot('sunset-duel-warning');
  await walk(923);
  await autoUntil(id => window.lab.frame.story.quests[id]?.count >= 3, duel);
  await inspect(duel, 4, 1408);
  await cross('natlan-sunset-rostrum');
  await inspect(duel, 5, 853, 390);
  await cross(hub);
 });
}

async function playNatlanNeighbors(context) {
 const {page, drive, frame, focus, key, hold, wait, cross, collect, quest, shot, data} = context;
 const {walk, changeHeight, count} = drive;
 const kachina = 'natlan-kachina-charms';
 const mualani = 'natlan-mualani-surf';
 const kinich = 'natlan-kinich-ambush';
 const xilonen = 'natlan-xilonen-springs';
 const iansan = 'natlan-iansan-self-test';

 async function inspect(id, n, x, label, y) {
  await walk(x);
  if (y !== undefined) {
   await focus();
   await changeHeight(y);
  }
  await collect(x, label);
  if (n !== undefined) await count(id, n);
 }

 async function autoClear(id, n, x) {
  await walk(x);
  await page.locator('#auto').click();
  try {
   await count(id, n);
  } finally {
   await page.locator('#auto').click();
   await wait(() => !window.lab.frame.auto);
  }
 }

 await quest(kachina, async () => {
  await inspect(kachina, 1, 452, 'カチーナと採集の相談をする');
  // The solar court is just to the left of the charm trail entrance.
  await walk(681);
  await cross('natlan-charm-trail');
  await inspect(kachina, 2, 331, '足元の青緑の小片を拾う');
  await autoClear(kachina, 3, 570);
  await inspect(kachina, 4, 1116, 'カチーナから紫の小片を受け取る');
  await inspect(kachina, 5, 1480, '大岩のふもとで琥珀色の小片を拾う', 386);
  await cross(hub);
  await inspect(kachina, undefined, 452, '石飾りの色と並びを選ぶ');
  await page.locator('#stoneColor').selectOption('teal');
  await page.locator('#stonePattern').selectOption('row');
  await wait(() => window.lab.frame.storyStonePair?.color === 'teal' &&
   window.lab.frame.storyStonePair.pattern === 'row');
  await page.locator('#stoneOrnamentsConfirm').click();
  await count(kachina, 6);
 });

 await quest(mualani, async () => {
  await inspect(mualani, 1, 302, 'ムアラニに水遊びの話を聞く');
  await cross('natlan-surf-run');
  await inspect(mualani, 2, 190, '練習ボードに乗る');
  await focus();
  await hold('KeyD', async () => {
   for (const [from, after] of [[470, 690], [1018, 1280]]) {
    const go = x => wait(x => {
     const f = window.lab.frame;
     return f.actors[f.active - 1].x >= x;
    }, x);
    await go(from);
    await page.keyboard.press('Space');
    await go(after);
   }
   await count(mualani, 3);
  });
  await cross('natlan-surf-cove');
  await inspect(mualani, undefined, 445, 'コホラ竜と返球遊びを始める');
  await wait(() => window.lab.frame.storySurf?.ready);
  await key('KeyJ');
  await count(mualani, 4);
  await cross(hub);
 });

 await quest(kinich, async () => {
  await inspect(kinich, 1, 392, 'キィニチに狩りの話を聞く');
  await cross('natlan-kinich-hunt');
  for (let strike = 0; strike < 125; strike++) {
   const current = await frame();
   if (current.story.quests[kinich].count === 2) break;
   const hunt = current.storyKinichHunt;
   if (!['scouting', 'engaged'].includes(hunt.phase)) {
    await wait(id => window.lab.frame.storyKinichHunt?.phase === 'engaged' ||
     window.lab.frame.story.quests[id].count === 2, kinich);
    continue;
   }
   const actor = current.actors[current.active - 1];
   const offset = hunt.beast.x - actor.x;
   if (Math.abs(offset) > 42) await walk(hunt.beast.x - Math.sign(offset) * 34);
   const atBeast = await frame();
   if (!atBeast.storyKinichHunt.beast) continue;
   const player = atBeast.actors[atBeast.active - 1];
   const facing = atBeast.storyKinichHunt.beast.x >= player.x ? 1 : -1;
   await focus();
   if (player.dir !== facing) {
    await hold(facing > 0 ? 'KeyD' : 'KeyA', () => wait(dir => {
     const f = window.lab.frame;
     return f.actors[f.active - 1].dir === dir;
    }, facing));
   }
   const started = (await frame()).t;
   await hold('KeyJ', () => wait(({id, started}) => window.lab.frame.t >= started + 0.35 ||
    window.lab.frame.story.quests[id].count === 2, {id: kinich, started}));
  }
  assert.equal((await frame()).story.quests[kinich].count, 2);
  assert.equal((await frame()).story.quests[kinich].huntNotes.outcome, 'direct');
  await cross(hub);
 });

 await quest(xilonen, async () => {
  await inspect(xilonen, 1, 244, 'シロネンに試作品の話を聞く');
  await cross('natlan-xilonen-workshop');
  await inspect(xilonen, undefined, 235, '高い型を試す');
  await key('Space');
  await wait(() => window.lab.frame.storySpringCourse?.phase === 'idle' &&
   window.lab.frame.storySpringCourse.samples?.high > 100);
  await inspect(xilonen, undefined, 442, '低い型を試す');
  await key('Space');
  await count(xilonen, 2);
  await inspect(xilonen, undefined, 650, '三つの踏み台を組み替える');
  for (const [slot, name, type] of [
   ['rise', '高い段差', 'high'], ['roof', '低い天井', 'low'], ['reach', '横に離れた足場', 'low'],
  ]) {
   await page.getByLabel(name, {exact: true}).selectOption(type);
   await wait(([slot, type]) => window.lab.frame.storySpringCourse.layout?.[slot] === type, [slot, type]);
  }
  await page.locator('#springLayoutSave').click();
  await count(xilonen, 3);
  await cross('natlan-xilonen-course');
  await inspect(xilonen, undefined, 139, '試走を始める');
  await wait(() => window.lab.frame.storySpringCourse?.phase === 'lap');
  for (const [section, x] of [[1, 246], [2, 665], [3, 1066]]) {
   await walk(x);
   await focus();
   await hold('KeyD', async () => {
    await page.keyboard.press('Space');
    await wait(n => window.lab.frame.storySpringCourse?.section > n, section);
   });
  }
  await hold('KeyD', () => wait(() => window.lab.frame.storySpringCourse?.result?.kind === 'lap'));
  await count(xilonen, 4);
  await shot('xilonen-spring-course');
  await cross(hub);
 });

 await quest(iansan, async () => {
  const iansanCourse = 'natlan-iansan-training';
  async function markersAndTargets() {
   await walk(419);
   await focus();
   await hold('Space', () => wait(() => window.lab.frame.storyIansan?.marker));
   for (const [x, remaining] of [[659, 2], [720, 1], [778, 0]]) {
    if ((await frame()).storyIansan.remaining <= remaining) continue;
    await walk(x);
    await focus();
    await hold('KeyJ', () => wait(n => window.lab.frame.storyIansan?.remaining <= n, remaining));
   }
  }
  async function finishLap(n) {
   await focus();
   await hold('KeyD', () => wait(({id, n}) => window.lab.frame.story.quests[id].count === n &&
    window.lab.frame.storyIansan?.panel, {id: iansan, n}));
  }
  await inspect(iansan, 1, 715, 'イアンサに訓練の話を聞く');
  await cross(iansanCourse);
  await inspect(iansan, undefined, 155, '最初の一周を始める');
  await wait(() => window.lab.frame.storyIansan?.remaining === 3);
  await markersAndTargets();
  await walk(1112);
  await wait(() => window.lab.frame.storyIansan?.hits > 0);
  await inspect(iansan, undefined, 1231, '水場で回復する');
  await finishLap(2);
  await page.getByRole('button', {name: '的をまとめて攻撃する', exact: true}).click();
  await count(iansan, 3);
  await inspect(iansan, undefined, 155, 'もう一周する');
  await wait(() => window.lab.frame.storyIansan?.remaining === 3);
  await markersAndTargets();
  await finishLap(4);
  const results = (await frame()).storyIansan;
  assert.equal(results.focus, 'group');
  assert.ok(results.baseline?.ticks > 0 && results.retest?.ticks > 0);
  await page.keyboard.press('Escape');
  await page.locator('#iansanReview').waitFor({state: 'hidden'});
  await cross(hub);
  data.iansanRounds = {baseline: results.baseline, retest: results.retest};
 });
}

const entry = 'natlan-entry';
const ridge = 'nat-wp-72413';
const slope = 'nat-wp-72414';
const boulder = 'nat-wp-72440';
const port = 'natlan-port';
const ship = 'natlan-voyage';
const arrival = 'nod-port';
const destination = 'nod-town';
const portRoute = ['natlan-quarry-road', 'natlan-field', port];
const finalRoute = [...portRoute, ship, arrival, 'nod-field', destination];
const quests = [
 'natlan-ridge-flag', 'natlan-two-trials', 'natlan-sunset-duel',
 'natlan-kachina-charms', 'natlan-mualani-surf', 'natlan-kinich-ambush',
 'natlan-xilonen-springs', 'natlan-iansan-self-test',
];
const grounds = [
 {node: 'natlan-terrace-red-clay', origin: boulder, required: 110, target: 115},
 {node: 'natlan-east-valley-rocks', origin: slope, required: 115, target: 119},
 {node: 'sites-hunt-73159', origin: slope, required: 119, target: 120},
];

await runBrowserCampaign({
 previous: process.env.LAB_FONTAINE_OUTPUT || 'work/fontaine-browser-journey',
 sourceName: 'natlan-save.json',
 output,
 start: {node: hub, level: 100},
 async play(context) {
 const {page, drive, frame, key, wait, cross, mark, marked, checkpoint,
  openMap, select, closeMap, data, finish, stage} = context;
 const {walk, warp} = drive;
 const hunts = data.hunts ??= [];

 await playNatlanChapter(context);
 await playNatlanNeighbors(context);

 async function auto(on) {
  if ((await frame()).auto === on) return;
  await page.locator('#auto').click();
  await wait(on => window.lab.frame.auto === on, on);
 }

 stage('Check the merchant ferry and visit the hunting crossroads');
 if (!marked('natlan-voyage-locked')) {
  await cross(...portRoute);
  await walk(720);
  const portal = (await frame()).storyNearbyPortal;
  assert.deepEqual([portal?.to, portal?.level, portal?.available], [ship, 120, false]);
  await key('KeyF');
  assert.equal((await frame()).story.node, port);
  await openMap('all', 'region-06');
  const guide = await select(ship);
  assert.equal(guide.requiredLevel, 120);
  assert.equal(guide.levelExpRemaining, portal.levelExpRemaining);
  await closeMap();
  await warp(hub);
  await cross(entry, ridge, slope, boulder);
  await openMap('hunt', 'region-06');
  data.huntGates = {};
  for (const {node, required} of grounds) {
   const guide = await select(node);
   const level = (await frame()).progression.level;
   assert.equal(guide.status, level >= required ? 'ready' : 'blocked');
   if (guide.status === 'blocked') assert.equal(guide.reason, '必要Lv' + required);
   data.huntGates[node] = {required, initialStatus: guide.status};
  }
  await closeMap();
  await warp(hub);
  await checkpoint('natlan-voyage-locked');
 }
 if (stopBeforeHunting) {
  const current = await frame();
  assert.deepEqual([current.story.node, current.progression.level], [hub, 111]);
  return;
 }

 for (const {node, origin, target} of grounds) {
  stage(node);
  if ((await frame()).progression.level >= target) continue;
  await warp(origin);
  while ((await frame()).progression.level < target) {
   await cross(node);
   const before = await mark('hunt-start');
   await auto(true);
   const t = (await frame()).t;
   await wait(({t, target}) => {
    const f = window.lab.frame, a = f.actors[f.active - 1];
    return f.progression.level >= target || f.t - t >= 75 || a.hp < 65;
   }, {t, target}, 150000);
   await auto(false);
   const after = await mark('hunt-stop');
   assert.equal(after.returns, 0);
   assert.ok(after.kills > before.kills || (await drive.actor()).hp < 65);
   hunts.push({stage: node, kills: after.kills - before.kills, exp: after.killExp - before.killExp,
    luaSeconds: Math.round((after.luaSeconds - before.luaSeconds) * 100) / 100});
   await cross(origin);
   await warp(hub);
   const level = (await frame()).progression.level;
   await checkpoint(level >= target ? 'lv' + target : 'hunt-return-' + hunts.length);
   if (level < target) await warp(origin);
  }
 }

 stage('Nod-Krai ferry');
 const atPort = await drive.node() === port;
 await openMap('all', 'region-07');
 const guide = await select(destination);
 assert.equal(guide.status, 'ready');
 assert.deepEqual(guide.stops.map(leg => leg.id), atPort ? finalRoute.slice(portRoute.length) : finalRoute);
 const ferryModes = ['boat', 'boat', 'walk', 'walk'];
 assert.deepEqual(guide.stops.map(leg => leg.mode), atPort ? ferryModes : ['walk', 'walk', 'walk', ...ferryModes]);
 await page.locator('#worldAtlas').screenshot({path: output + '/nod-guide.png'});
 await closeMap();
 if (!atPort) await cross(...portRoute);
 await cross(ship);
 const voyage = (await frame()).voyage;
 assert.equal(voyage.destination, arrival);
 assert.equal(voyage.total, 90);
 await openMap('all', 'region-07');
 const afterOpen = (await frame()).voyage.seconds;
 await page.waitForTimeout(100);
 assert.equal((await frame()).voyage.seconds, afterOpen);
 await closeMap();
 await wait(id => window.lab.frame.story.node === id, arrival, 160000);
 assert.equal(Boolean((await frame()).voyage), false);
 data.ferry = {seconds: voyage.total, mapPausedVoyage: true};
 await cross('nod-field', destination);
 await finish({node: destination, name: 'nod-save', level: 120, quests, nextQuest: 'nod-first-treasure'});
 }
});
