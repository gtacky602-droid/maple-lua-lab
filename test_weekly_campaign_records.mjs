import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [source, output] = process.argv.slice(2);
assert(source && output, 'Usage: node test_weekly_campaign_records.mjs SAVE.json OUTPUT.json');
const raw = await fs.readFile(source);
const seed = JSON.parse(raw);
const read = async file => JSON.parse(await fs.readFile(file,'utf8'));
const {nodes,quests} = await read('content/story-graph.json');
const catalog = await read('content/weekly-boss-spawns.json');
const out = path.dirname(output);
await fs.mkdir(out,{recursive:true});
const browser = await chromium.launch({channel:'chrome'});
try {
 const page = await browser.newPage({viewport:{width:1240,height:940}});
 const errors = [];
 page.on('pageerror',error => errors.push(error.message));
 const map = Object.fromEntries(nodes.map(node => [node.id,node]));
 const drive = waypointDriver(page,map);
 const frame = () => page.evaluate(() => window.lab.frame);
 const atlas = page.locator('#worldAtlas'), desk = page.locator('#weeklyDesk');
 const wait = (fn,arg) => page.waitForFunction(fn,arg,{timeout:20000});
 const waitForSave = () => wait(({total,key}) => {
  const f = window.lab?.frame;
  return f?.progression?.total === total && f?.story?.node === key;
 },{total:seed.progression.total,key:seed.story.node});
 await page.goto(process.env.LAB_URL || 'http://127.0.0.1:51628/');
 await wait(() => window.lab?.frame);
 await page.locator('#importSave').setInputFiles(source);
 await waitForSave();
 await page.reload();
 await wait(() => window.lab?.frame);
 await page.locator('#loadProgress').click();
 await waitForSave();
 const restored = await frame();
 assert.deepEqual(restored.story.quests,seed.story.quests);
 assert.deepEqual(restored.endgame.weekly,seed.endgame.weekly);
 assert.deepEqual(restored.endgame.stygian,seed.endgame.stygian);
 if (!restored.holdAllyFire) await page.locator('#allyFire').click();
 await wait(() => window.lab.frame.holdAllyFire);
 const results = [];
 for (const spec of catalog.weeklyBosses) {
  const quest = quests.find(q => q.target === spec.storyChallenge && q.kind === 'boss');
  assert.ok(quest,spec.id);
  if (await drive.node() !== quest.hub) await drive.warp(quest.hub);
  await page.locator('#game').click();
  await page.keyboard.press('KeyM');
  await atlas.waitFor();
  const world = page.locator('#atlasWorld');
  if (await world.isEnabled()) await world.click();
  await wait(() => window.lab.frame.worldMap?.region === 'world');
  await page.locator('#atlasLayer').selectOption('boss');
  await page.locator('#atlasField').selectOption(spec.node);
  await wait(id => window.lab.frame.worldMap?.selected?.id === id,spec.node);
  const guide = (await frame()).worldMap.guide;
  assert.equal(guide.status,'ready',spec.id);
  assert.match(await page.locator('#atlasBossCommissions').textContent(),/完了/);
  const stops = guide.stops.map(({id,from,mode}) => ({id,from,mode}));
  const last = stops.at(-1);
  assert.equal(last.id,spec.node);
  await page.keyboard.press('Escape');
  await atlas.waitFor({state:'hidden'});
  for (const stop of stops.slice(0,-1)) await drive.cross(stop.id);
  const gate = map[last.from].exits.find(edge => edge.to === last.id);
  assert.ok(gate,spec.id);
  if (spec.original) {
   await drive.cross(spec.node,gate.x);
   await wait(id => window.lab.frame.weeklyBoss?.id === id,spec.id);
   assert.equal(await desk.isHidden(),true);
   assert.equal(restored.endgame.bosses[spec.id].clears,1);
   results.push({id:spec.id,node:spec.node,stops,originalClear:1,usedOriginalGate:true});
   continue;
  }
  await drive.walk(gate.x);
  await drive.changeHeight(gate.y??480);
  await wait(id => window.lab.frame.weeklyDesk?.id === id,spec.id);
  await desk.waitFor();
  const modes = {};
  const offered = (await frame()).weeklyDesk.modes;
  assert.deepEqual(offered.map(mode=>mode.id),['entry','standard','advanced','expert']);
  for (const mode of offered) {
   await page.locator('#weeklyDifficulty').selectOption(mode.id);
   const expected = seed.endgame.weekly[spec.id+':'+mode.id];
   const history = page.locator('#weeklyChallengeRecord');
   assert.ok((await history.textContent()).includes(expected.clears+'勝'),spec.id);
   assert.ok((await history.textContent()).includes((expected.bestTicks/60).toFixed(1)+'秒'),spec.id);
   assert.doesNotMatch(await page.locator('#weeklyChallengeDetails').textContent(),/初回追加/);
   modes[mode.id] = expected.clears;
  }
  if (spec.controller==='primal_fire') await desk.screenshot({path:path.join(out,'weekly-campaign-desk.png')});
  results.push({id:spec.id,node:spec.node,stops,modes});
  console.log('Verified weekly approach and records:',spec.id);
 }
 assert.deepEqual(errors,[]);
 await fs.writeFile(output,JSON.stringify({
  sourceSha256:createHash('sha256').update(raw).digest('hex'),
  reports:Object.values(restored.story.quests).filter(q => q.status==='complete').length,
  stygianRecords:Object.keys(restored.endgame.stygian).length,results,errors
 },null,2)+'\n');
 console.log('Chrome verified the approaches and saved results of all',results.length,'weekly encounters.');
} finally {
 await browser.close();
}
