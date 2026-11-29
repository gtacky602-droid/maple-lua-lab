import assert from 'node:assert/strict';
import {runBrowserCampaign} from './tools/browser_campaign_test.mjs';

const hub = 'fontaine-hub';
const field = 'fontaine-field';
const rehearsal = 'fontaine-rehearsal-room';
const arena = 'fontaine-grand-stage';
const inlet = 'fon-wp-50035';
const mountain = 'fon-wp-50036';
const destination = 'natlan-hub';
const quests = [
 'fontaine-moon-parcel', 'fontaine-understage-crew', 'fon-furina-cues',
 'fontaine-grand-finale', 'fon-emilie-scent', 'fon-navia-photo',
 'fon-lyney-magic', 'fon-freminet-dive',
];
const hunting = [
 ['fontaine-beryl-bank', inlet, 91, 95],
 ['fontaine-beryl-foothills', mountain, 95, 99],
 ['sites-hunt-50034', inlet, 99, 100],
];
const output = process.env.LAB_TEST_OUTPUT || 'work/fontaine-browser-journey';

await runBrowserCampaign({
 previous: process.env.LAB_SUMERU_OUTPUT || 'work/sumeru-browser-journey',
 sourceName: 'fontaine-save.json',
 output,
 start: {node: hub, level: 80},
 async play(context) {
  const {page, drive, frame, focus, key, hold, wait, cross, collect, quest,
   mark, marked, checkpoint, openMap, select, closeMap, data, finish, stage, shot} = context;
  const {walk, changeHeight, count, warp, actor} = drive;
  const hunts = data.hunts ??= [];
  const guides = data.guides ??= {};
  const progress = (id, n) => wait(([id, n]) => window.lab.frame.story.quests[id]?.count >= n, [id, n], 35000);
  const phase = (field, name) => wait(([field, name]) => window.lab.frame[field]?.phase === name, [field, name]);
  const cart = name => phase('storyTheaterCart', name);
  const cue = name => page.locator(`#furinaRehearsal [data-rehearsal-cue="${name}"]`);

  async function point(x, y = 480) {
   const current = await frame();
   if (current.storySwim || current.storyToyDive) {
    await focus();
    await changeHeight(y);
    await walk(x);
    return;
   }
   await walk(x);
   await wait(() => {
    const f = window.lab.frame;
    return f.actors.find(a => a.id === f.active).ground;
   });
   await focus();
   await changeHeight(y);
  }

  async function inspect(id, n, x, y = 480, label) {
   await point(x, y);
   await collect(x, label);
   if (n !== undefined) await count(id, n);
  }

  async function choose(label) {
   for (let attempt = 0; attempt < 6; attempt++) {
    if ((await frame()).storyAirflow?.selection === label) break;
    const before = (await frame()).storyAirflow?.selection ?? null;
    await key('KeyG');
    await wait(before => !!window.lab.frame.storyAirflow && window.lab.frame.storyAirflow.selection !== before, before);
   }
   assert.equal((await frame()).storyAirflow?.selection, label);
   await page.locator('#airflowCommit').click();
  }

  async function auto(on) {
   if ((await frame()).auto === on) return;
   await page.locator('#auto').click();
   await wait(on => window.lab.frame.auto === on, on);
  }

  async function autoUntil(id, n) {
   await auto(true);
   try {
    await progress(id, n);
   } finally {
    await auto(false);
   }
  }

  async function jumpAcross(from, to, y) {
   await walk(from);
   await focus();
   await hold('Space', async () => {
    await hold('KeyD', () => wait(to => window.lab.frame.actors[0].x >= to - 8, to));
    await wait(y => window.lab.frame.actors[0].ground && window.lab.frame.actors[0].y === y, y);
   });
  }

  async function guide(id, key = id) {
   const row = await select(id);
   guides[key] = {status: row.status, reason: row.reason, stops: row.stops.map(stop => [stop.id, stop.mode])};
   return row;
  }

  async function followGuide(id) {
   await openMap('all', 'region-05');
   const route = await guide(id);
   assert.equal(route.status, 'ready');
   await closeMap();
   for (const stop of route.stops) await drive.cross(stop.id, stop.gateX);
  }

  const [parcel, understage, furina, finale, emilie, navia, lyney, freminet] = quests;
  const loft = 'fontaine-moon-fly-loft';
  await quest(parcel, async () => {
   const quay = 'fontaine-delivery-quay';
   const hall = 'fontaine-old-scenery-door';
   await cross('fontaine-parcel-counter');
   await inspect(parcel, 1, 320);
   await cross(quay);
   await inspect(parcel, 2, 508);
   await inspect(parcel, 3, 900);
   await point(1038);
   await choose('水路に沈んだ');
   await wait(() => window.lab.frame.storyNotice?.includes('布は乾いています'));
   await count(parcel, 3);
   await choose('旧搬入口へ運んだ');
   await count(parcel, 4);
   await point(1178);
   await key('KeyG');
   await cart('waitingForPlayer');
   await shot('parcel-meka-waiting');
   await walk(1410);
   await cart('following');
   await walk(1634);
   await cart('parked');
   await count(parcel, 5);
   await cross(hall);
   await point(400);
   await key('KeyJ');
   await point(800, 390);
   await key('KeyJ');
   await autoUntil(parcel, 6);
   await cross(loft);
   await inspect(parcel, 7, 863, 391);
   await shot('moon-fly-loft');
   await cross(hub);
   data.parcelEscort = {falseLeadRejected: true, waitedForPlayer: true, reachedOldDoor: true};
  });

  await quest(understage, async () => {
   const wings = 'fontaine-stage-wings';
   const catwalk = 'fontaine-lift-catwalk';
   const workfloor = 'fontaine-understage-workfloor';
   await cross(loft, wings);
   await inspect(understage, 1, 366);
   await inspect(understage, 2, 866);
   await point(868, 400);
   await point(1057, 321);
   await cross(catwalk);
   await point(524, 390);
   await cross(workfloor);
   await point(552);
   await choose('板を寝かせる');
   await wait(() => window.lab.frame.storyNotice?.includes('飛び道具を止められません'));
   await count(understage, 2);
   await choose('板を立てる');
   await count(understage, 3);
   await wait(() => window.lab.frame.storyTheaterWave?.raised);
   await shot('raised-wave-board');
   await jumpAcross(620, 750, 390);
   await walk(930);
   await key('KeyJ');
   await walk(1327);
   await key('KeyJ');
   await autoUntil(understage, 4);
   await cross('fontaine-parcel-storeroom');
   await inspect(understage, 5, 292);
   await inspect(understage, 6, 534);
   await inspect(understage, 7, 833, 390);
   await point(1008);
   await choose('受領の前に盗まれた');
   await wait(() => window.lab.frame.storyNotice?.includes('受領の署名'));
   await count(understage, 7);
   await choose('旧劇場宛てとして受け取った');
   await count(understage, 8);
   await inspect(understage, 9, 1162);
   await cross(rehearsal);
   await inspect(understage, 10, 764);
   await cross(hub);
   data.understage = {raisedWaveBoard: true, incorrectReceiptRejected: true};
  });

  await quest(furina, async () => {
   await cross(rehearsal);
   await inspect(furina, 1, 245, 480, 'フリーナと舞台係に話を聞く');
   await inspect(furina, undefined, 454, 480, '装置を一つずつ試す');
   for (const id of ['curtain', 'lamp', 'wave']) {
    await wait(id => window.lab.frame.storyFurinaRehearsal?.cue === id, id);
    await cue(id).click();
   }
   await count(furina, 2);
   await inspect(furina, undefined, 454, 480, '一拍置く稽古を始める');
   await cue('pair').click();
   await wait(() => window.lab.frame.storyFurinaRehearsal?.message.includes('一拍待ち'));
   await wait(() => window.lab.frame.storyFurinaRehearsal?.ready);
   await key('KeyG');
   await wait(() => window.lab.frame.storyFurinaRehearsal?.cue === 'wave');
   await wait(() => window.lab.frame.storyFurinaRehearsal?.ready);
   await shot('furina-wave-cue');
   await cue('wave').click();
   await count(furina, 3);
   await inspect(furina, 4, 245, 480, '拍手を受け取る');
   await cross(hub);
  });

  await quest(finale, async () => {
   await cross('fontaine-stage-watch');
   await inspect(finale, 1, 424);
   await cross('fontaine-scenery-booth');
   await point(700);
   await choose('床板を伸ばして上段を広げる');
   await count(finale, 2);
   await cross('fontaine-grand-stage-approach');
   assert.equal((await frame()).storyStageLayout, 'deck');
   await point(570, 391);
   await walk(972);
   await key('KeyJ');
   await point(1350);
   await key('KeyJ');
   await autoUntil(finale, 3);
   await cross(arena);
   await walk(858);
   await wait(() => Object.values(window.lab.frame.fieldBoss?.zones ?? {}).some(zone => !zone.active));
   await shot('finale-boss');
   await walk(910);
   await autoUntil(finale, 4);
   assert.equal((await frame()).fieldBoss, undefined);
   await inspect(finale, 5, 1176);
   await point(1447, 390);
   await key('KeyG');
   await phase('storyTheaterPerformance', 'wait');
   await key('KeyG');
   await wait(() => window.lab.frame.storyNotice?.includes('まだ合図の前'));
   await count(finale, 5);
   await phase('storyTheaterPerformance', 'cue');
   await key('KeyG');
   await count(finale, 6);
   await phase('storyTheaterPerformance', 'performed');
   await shot('finale-applause');
   await cross(hub);
   data.finale = {layout: 'deck', guardLevels: 2, bossCleared: true, earlyCueRejected: true};
  });

  await quest(emilie, async () => {
   const atelier = 'fon-emilie-atelier';
   await cross(atelier);
   await inspect(emilie, 1, 456, 480, 'エミリエに依頼の話を聞く');
   await cross('fon-emilie-scent-shore');
   await inspect(emilie, 2, 347, 480, '淡紫の港花を摘む');
   await inspect(emilie, 3, 664, 394, '乾いた香り葉を拾う');
   await point(1030);
   await hold('KeyJ', () => progress(emilie, 4));
   await inspect(emilie, 5, 1325, 480, '岸に流れ着いた木片を拾う');
   await cross(atelier);
   await inspect(emilie, 6, 456, 480, '海の気配が強い試作品を試す');
   await inspect(emilie, 7, 1080, 480, '依頼主に思い出を聞く');
   await point(800);
   await wait(() => window.lab.frame.storyNearbyMilestone?.label === '花のやわらかさを選ぶ');
   await key('KeyG');
   await count(emilie, 8);
   await inspect(emilie, 9, 1080, 480, '出来上がった香りを渡す');
   await cross(hub);
  });

  await runFontaineDetours({navia, lyney, freminet, hub, rehearsal, page, wait, frame, key, quest,
   count, cross, inspect, point, shot, phase, walk, data});

  stage('Natlan and Beryl gates');
  if (!marked('natlan-level-gate')) {
   await cross(field);
   await point(1380);
   const blocked = (await frame()).storyNearbyPortal;
   assert.deepEqual([blocked?.to, blocked?.level, blocked?.available], ['natlan-entry', 100, false]);
   await key('KeyF');
   assert.equal((await frame()).story.node, field);
   await followGuide(inlet);
   await openMap('hunt', 'region-05');
   for (const [id, , level] of hunting) {
    const row = await guide(id, id + '-before-hunt');
    const current = (await frame()).progression.level;
    assert.equal(row.status, current >= level ? 'ready' : 'blocked');
    if (row.status === 'blocked') assert.equal(row.reason, '必要Lv' + level);
   }
   await closeMap();
   await warp(hub);
   await checkpoint('natlan-level-gate');
  }

  for (const [site, parent, , threshold] of hunting) {
   stage(site);
   if ((await frame()).progression.level >= threshold) continue;
   const visited = (await frame()).story.visited;
   if (visited?.[parent]) await warp(parent);
   else await followGuide(parent);
   while ((await frame()).progression.level < threshold) {
    await cross(site);
    if (site === 'sites-hunt-50034') await walk(2370);
    const before = await mark('hunt-start');
    await auto(true);
    const started = (await frame()).t;
    await wait(({t, threshold}) => {
     const f = window.lab.frame, a = f.actors[f.active - 1];
     return f.progression.level >= threshold || f.t - t >= 75 || a.hp < 65;
    }, {t: started, threshold}, 150000);
    await auto(false);
    const after = await mark('hunt-stop');
    assert.equal(after.returns, 0);
    assert.ok(after.kills > before.kills || (await actor()).hp < 65);
    hunts.push({site, kills: after.kills - before.kills, exp: after.killExp - before.killExp,
     luaSeconds: Math.round((after.luaSeconds - before.luaSeconds) * 100) / 100});
    await cross(parent);
    await warp(hub);
    const level = (await frame()).progression.level;
    await checkpoint(level >= threshold ? 'lv' + threshold : 'hunt-return-' + hunts.length);
    if (level < threshold) await warp(parent);
   }
  }

  stage('Natlan crossing');
  await openMap('all', 'region-06');
  const route = await guide(destination);
  assert.equal(route.status, 'ready');
  assert.deepEqual(route.stops.map(stop => [stop.id, stop.mode]),
   [[field, 'walk'], ['natlan-entry', 'walk'], [destination, 'walk']]);
  await page.locator('#worldAtlas').screenshot({path: output + '/natlan-guide.png'});
  await closeMap();
  await cross(field, 'natlan-entry', destination);
  await finish({node: destination, name: 'natlan-save', level: 100, quests, nextQuest: 'natlan-ridge-flag'});
 }
});

async function runFontaineDetours({navia, lyney, freminet, hub, rehearsal, page, wait, frame, key, quest,
 count, cross, inspect, point, shot, phase, walk, data}) {
 await quest(navia, async () => {
  const panel = page.locator('#groupPhoto');
  const confirm = page.locator('#groupPhotoConfirm');
  await cross('fon-photo-terrace');
  const errands = [
   [210, 'ナヴィアに話を聞く'], [365, '荷受けの木箱を持つ'], [547, '荷置き場に箱を置く'],
   [720, '配達札を受け取りと配達に分ける'], [897, 'カメラの台を支えて整備士を手伝う'],
  ];
  for (const [i, [x, label]] of errands.entries()) {
   await inspect(navia, i + 1, x, 480, label);
  }
  await inspect(navia, undefined, 1066, 480, '椅子と台を並べる');
  await panel.waitFor();
  assert.equal(await confirm.isDisabled(), true);
  await page.locator('#groupPhotoSeat').selectOption('side');
  await wait(() => window.lab.frame.storyNaviaPhoto?.ready);
  await confirm.click();
  await count(navia, 6);
  await panel.waitFor({state: 'hidden'});
  await inspect(navia, undefined, 1066, 480, 'タイマーを巻く');
  await wait(() => window.lab.frame.storyNaviaPhoto?.remaining > 0);
  await walk(1442);
  await count(navia, 7);
  await inspect(navia, undefined, 1724, 480, '二枚の写真を見比べる');
  await panel.getByRole('heading', {name: '掲示する写真を選ぶ'}).waitFor();
  assert.equal(await panel.locator('figure:visible').count(), 2);
  await panel.getByRole('button', {name: '休憩写真を掲示する'}).click();
  await count(navia, 8);
  await point(1843);
  await key('KeyF');
  await wait(() => window.lab.frame.story.node === 'fontaine-hub');
  data.photoPosted = '休憩写真';
 });

 await quest(lyney, async () => {
  const wings = 'fon-magic-wings';
  const seats = 'fon-magic-seats';
  await cross(rehearsal, wings);
  await inspect(lyney, 1, 219, 480, 'リネとリネットに段取りを聞く');
  await inspect(lyney, 2, 553, 392, '上段から箱の通り道を調べる');
  await cross(seats);
  await inspect(lyney, 3, 424, 480, '客席から舞台を見渡す');
  await cross(wings);
  await inspect(lyney, undefined, 819, 480, '合図に合わせて箱を送る');
  await phase('storyLyneyMagic', 'wheel');
  await count(lyney, 4);
  await wait(() => window.lab.frame.storyNotice?.includes('ここで止めよう'));
  await inspect(lyney, 5, 1303, 480, '逆光の影絵を使う');
  assert.equal((await frame()).storyLyneyMagic.variant, 'light');
  await inspect(lyney, undefined, 1179, 480, '新しい演目の合図を待つ');
  await phase('storyLyneyMagic', 'cue');
  await key('KeyG');
  await phase('storyLyneyMagic', 'reveal');
  await count(lyney, 6);
  await cross(seats);
  await inspect(lyney, undefined, 424, 480, '客席から演目を見る');
  await phase('storyLyneyMagic', 'reveal');
  await shot('lyney-backlit-reveal');
  await count(lyney, 7);
  await cross(hub);
  data.lyneyBackdrop = 'light';
 });

 await quest(freminet, async () => {
  const water = 'fon-toy-shallows';
  const before = await frame();
  await inspect(freminet, 1, 477, 480, 'フレミネと玩具を点検する');
  await cross(water);
  assert.equal(await page.locator('#companionStatus').isHidden(), true);
  await inspect(freminet, 2, 291, 216, '泡の向きを確かめる');
  await inspect(freminet, 3, 525, 368, '岩の陰の流れを調べる');
  await inspect(freminet, 4, 715, 261, '玩具が止まった場所を調べる');
  await point(743, 261);
  await page.keyboard.down('KeyD');
  try {
   await wait(() => window.lab.frame.storyToyDive?.pushed);
  } finally {
   await page.keyboard.up('KeyD');
  }
  await page.locator('#diveReset').click();
  await wait(() => window.lab.frame.storyNotice?.includes('回収灯へ戻り'));
  await inspect(freminet, 5, 961, 379, '泡の列に目印を置く');
  assert.equal((await frame()).storyToyDive.marker, '泡の列');
  await wait(() => window.lab.frame.storyToyDive?.toy?.arrived === true);
  await point(1250, 386);
  await inspect(freminet, 6, 1354, 304, '玩具の帰還を見届ける');
  await shot('freminet-toy-return');
  await driveSwimExit();
  const after = await frame();
  assert.deepEqual([after.active, after.companion?.id], [before.active, before.companion?.id]);
  data.freminetDive = {currentPushedBack: true, marker: '泡の列', originalPartyRestored: true};

  async function driveSwimExit() {
   await point(1547, 250);
   await wait(() => window.lab.frame.storyNearbyPortal?.to === 'fontaine-hub' && window.lab.frame.storyNearbyPortal.available);
   await key('KeyF');
   await wait(() => window.lab.frame.story.node === 'fontaine-hub');
  }
 });
}
