import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [savePath, output] = process.argv.slice(2);
assert(savePath && output, 'Usage: node test_stygian_tier_expedition.mjs SAVE.json OUTPUT.json');
const raw = await fs.readFile(savePath);
const saved = JSON.parse(raw);
const read = async file => JSON.parse(await fs.readFile(file, 'utf8'));
const {matches} = await read('content/stygian-matches.json');
const graph = await read('content/story-graph.json');
const nodes = Object.fromEntries(graph.nodes.map(node => [node.id, node]));
const browser = await chromium.launch({channel:'chrome'});
try {
 const page = await browser.newPage({viewport:{width:1280,height:940}});
 const errors = [];
 page.on('pageerror', e => errors.push(e.message));
 const drive = waypointDriver(page, nodes);
 const atlas = page.locator('#worldAtlas');
 const record = page.locator('#stygianRecord');
 const frame = () => page.evaluate(() => window.lab.frame);
 const waitForSave = () => page.waitForFunction(({node,total}) => {
  const f = window.lab?.frame;
  return f?.story?.node === node && f.progression?.total === total;
 }, {node:saved.story.node,total:saved.progression.total});
 await page.goto(process.env.LAB_URL || 'http://127.0.0.1:51627/');
 await page.waitForFunction(() => window.lab?.frame);
 await page.locator('#importSave').setInputFiles(savePath);
 await waitForSave();
 await page.reload();
 await page.waitForFunction(() => window.lab?.frame);
 await page.locator('#loadProgress').click();
 await waitForSave();
 const restored = await frame();
 assert.deepEqual(restored.story.quests, saved.story.quests);
 assert.deepEqual(restored.endgame.stygian, saved.endgame.stygian);
 assert.deepEqual(restored.progression, saved.progression);
 const arenas = [];

 for (const [id, match] of Object.entries(matches)) {
  await drive.warp(match.hub);
  await page.locator('#game').click();
  await page.keyboard.press('KeyM');
  await atlas.waitFor();
  const world = page.locator('#atlasWorld');
  if (await world.isEnabled()) await world.click();
  await page.waitForFunction(() => window.lab.frame.worldMap?.region === 'world');
  await page.locator('#atlasLayer').selectOption('boss');
  await page.locator('#atlasField').selectOption(match.node);
  await page.waitForFunction(node => window.lab.frame.worldMap?.selected?.id === node, match.node);
  const guide = (await frame()).worldMap.guide;
  assert.equal(guide.status, 'ready', id);
  assert.deepEqual(guide.stops.map(({id,mode}) => [id,mode]), [[match.node,'walk']]);
  assert.match(await page.locator('#atlasBossCommissions').textContent(), /完了/);
  await page.keyboard.press('Escape');
  await atlas.waitFor({state:'hidden'});
  await drive.cross(match.node);
  await page.locator('#stygianDesk').waitFor();

  const modes = {};
  for (const mode of match.modes) {
   await page.locator('#stygianMode').selectOption(mode.id);
   await record.waitFor();
   const expected = saved.endgame.stygian[id+':'+mode.id];
   assert.match(await record.textContent(), new RegExp(expected.clears+'勝'));
   assert.match(await record.textContent(), new RegExp((expected.bestTicks/60).toFixed(1).replace('.', '\\.')+'秒'));
   assert.equal(await page.locator('#stygianStart').isEnabled(), true);
   assert.doesNotMatch(await page.locator('#stygianReward').textContent(), /初回は/);
   modes[mode.id] = expected.clears;
  }
  if (id === 'farka') await page.locator('#stygianDesk').screenshot({path:path.join(path.dirname(output),'stygian-tier-desk.png')});
  arenas.push({match:id, hub:match.hub, node:match.node, modes});
 }
 assert.deepEqual(errors, []);
 const completedReports = Object.values(restored.story.quests).filter(quest => quest.status === 'complete').length;
 const sha256 = createHash('sha256').update(raw).digest('hex');
 await fs.writeFile(output, JSON.stringify({sourceSha256:sha256, completedReports, arenas,
  walkedRoutes:drive.journeys, errors}, null, 2)+'\n');
 console.log('Chrome restored the records and followed the atlas approaches for all', arenas.length, 'Stygian arenas.');
} finally {
 await browser.close();
}
