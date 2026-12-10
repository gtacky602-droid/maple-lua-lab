import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {dvalinGate, driveDvalin} from './tools/browser_dvalin_test.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [source, output] = process.argv.slice(2);
assert(source && output, 'Usage: node test_weekly_campaign_dvalin.mjs SAVE.json OUTPUT.json');
const raw = await fs.readFile(source);
const seed = JSON.parse(raw);
const out = path.dirname(output);
await fs.mkdir(out, {recursive:true});
const {nodes} = JSON.parse(await fs.readFile('content/story-graph.json', 'utf8'));
const id = 'boss-29010101', quest = 'dvalin-weekly-commission';
const hub = 'mond-town', road = 'mond-road', arena = 'dvalin-sky-arena';
const ranked = id+':expert';
const browser = await chromium.launch({channel:'chrome'});
try {
 const page = await browser.newPage({viewport:{width:1240,height:940}});
 const drive = waypointDriver(page, Object.fromEntries(nodes.map(node => [node.id,node])));
 const wait = (fn,arg,timeout=25000) => page.waitForFunction(fn,arg,{timeout});
 const frame = () => page.evaluate(() => window.lab.frame);
 const errors = [];
 page.on('pageerror',error => errors.push(error.message));
 const atlas = page.locator('#worldAtlas'), desk = page.locator('#weeklyDesk');
 const start = page.locator('#weeklyChallengeStart'), detail = page.locator('#weeklyChallengeDetails');
 const difficulty = page.locator('#weeklyDifficulty');
 const stored = async () => {
  await page.locator('#saveProgress').click();
  await wait(() => document.getElementById('saveStatus').textContent.includes('保存しました'));
  return page.evaluate(() => JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
 };
 const reload = async (record) => {
  await page.reload();
  await wait(() => window.lab?.frame);
  await page.locator('#loadProgress').click();
  await wait(({total,key,clears}) => window.lab.frame.progression?.total === total
   && window.lab.frame.endgame?.weekly?.[key]?.clears === clears,
  {total:record.progression.total,key:ranked,clears:record.endgame.weekly[ranked].clears});
 };
 const approach = async () => {
  await drive.cross(road);
  await drive.walk(1280);
  await desk.waitFor();
  await difficulty.selectOption('expert');
 };
 const fight = async (first) => {
  const open = (await frame()).weeklyDesk;
  const mode = open.modes.find(m => m.id === 'expert');
  assert.equal(Boolean(mode.record),!first);
  assert.equal(mode.available,true);
  await start.click();
  await drive.waitNode(arena);
  const before = await frame();
  await page.locator('#game').click();
  await page.evaluate(() => {window.dvalinFight=true;window.dvalinResult=null;});
  await driveDvalin(page);
  await wait(() => window.dvalinResult,undefined,100000);
  const play = await page.evaluate(() => window.dvalinResult);
  assert.ok(play.won && play.returns === 0 && play.falls === 0);
  const victory = await frame();
  const payout = {first,xp:mode.xp+(first?mode.firstXp:0),mora:mode.mora+(first?mode.firstMora:0)};
  assert.deepEqual((({xp,mora,first})=>({xp,mora,first}))(victory.weeklyBoss.reward),payout);
  assert.equal(Object.keys(victory.weeklyBoss.reward.artifacts).length,payout.first?3:2);
  assert.equal(victory.progression.total-before.progression.total,payout.xp);
  assert.equal(victory.mora-before.mora,payout.mora);
  assert.equal(victory.endgame.weekly[ranked].clears,first?1:2);
  return {play,payout,clears:victory.endgame.weekly[ranked].clears};
 };
 const leave = async () => {
  await dvalinGate(page,35,road);
  await drive.cross(hub);
 };

 await page.goto(process.env.LAB_URL || 'http://127.0.0.1:51628/');
 await wait(() => window.lab?.frame);
 await page.locator('#importSave').setInputFiles(source);
 await wait(total => window.lab.frame.progression?.total === total,seed.progression.total);
 assert.equal((await frame()).progression.level,200);
 if (await drive.node() !== hub) await drive.warp(hub);
 await drive.accept(quest);
 await page.locator('#game').click();
 await page.keyboard.press('KeyM');
 await atlas.waitFor();
 await page.locator('#atlasLayer').selectOption('boss');
 await page.locator('#atlasField').selectOption(arena);
 await wait(arena => window.lab.frame.worldMap?.selected?.id === arena,arena);
 const guide = (await frame()).worldMap.guide;
 assert.equal(guide.status,'ready');
 assert.deepEqual(guide.stops.map(stop => stop.id),[road,arena]);
 await atlas.screenshot({path:path.join(out,'dvalin-weekly-atlas.png')});
 await page.keyboard.press('Escape');
 await atlas.waitFor({state:'hidden'});
 await approach();
 assert.match(await detail.textContent(),/初回追加/);
 const first = await fight(true);
 await leave();
 await drive.report(quest);
 const firstSave = await stored();
 const savedRemaining = firstSave.weeklyBosses[id].waitTicks;
 assert.ok(savedRemaining > 0);
 await reload(firstSave);
 await approach();
 const resumedRemaining = (await frame()).weeklyDesk.remaining;
 assert.ok(resumedRemaining > 0 && await start.isDisabled());
 assert.match(await detail.textContent(),/再出現まで/);
 assert.doesNotMatch(await detail.textContent(),/初回追加/);
 await desk.screenshot({path:path.join(out,'dvalin-weekly-cooldown.png')});
 await wait(() => !document.getElementById('weeklyChallengeStart').disabled,undefined,70000);
 const repeat = await fight(false);
 await leave();
 const save = await stored();
 await reload(save);
 const restored = await frame();
 assert.deepEqual(save.weapons,seed.weapons);
 assert.deepEqual(restored.story.quests[quest],save.story.quests[quest]);
 assert.equal(restored.story.quests[quest].status,'complete');
 assert.deepEqual(restored.endgame.stygian,seed.endgame.stygian);
 assert.equal(restored.endgame.weekly[ranked].clears,2);
 assert.deepEqual(errors,[]);
 await fs.writeFile(output,JSON.stringify({
  sourceSha256:createHash('sha256').update(raw).digest('hex'),
  arena, guide:guide.stops.map(({id,mode}) => ({id,mode})), first, repeat, savedRemaining,resumedRemaining,
  restoredReports:Object.values(restored.story.quests).filter(q => q.status === 'complete').length,
  priorStygianRecordsPreserved:true,errors
 },null,2)+'\n');
 console.log('Dvalin expert: atlas, first clear, cooldown, rematch and reload passed.');
} finally {
 await browser.close();
}
