import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const cases = [
 {
  level: 80,
  file: process.env.LAB_FONTAINE_LV80 || 'work/sumeru-browser-journey/fontaine-save.json',
  recommended: 'fontaine-field',
 },
 {
  level: 93,
  file: process.env.LAB_FONTAINE_LV93 || 'work/fontaine-browser-journey/checkpoint-natlan-level-gate.json',
  recommended: 'fontaine-beryl-bank',
 },
 {
  level: 96,
  file: process.env.LAB_FONTAINE_LV96 || 'work/fontaine-browser-journey/checkpoint-hunt-return-20.json',
  recommended: 'fontaine-beryl-foothills',
 },
];
if (process.env.LAB_FONTAINE_LV99) cases.push({
 level: 99,
 file: process.env.LAB_FONTAINE_LV99,
 recommended: 'sites-hunt-50034',
});
const graph = JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes = Object.fromEntries(graph.nodes.map(node => [node.id,node]));
const output = process.env.LAB_TEST_OUTPUT || 'work/fontaine-level-guide';
await fs.mkdir(output,{recursive:true});
const browser = await chromium.launch({channel:'chrome'});

async function inspectGuide(page,id) {
 await page.locator('#atlasField').selectOption(id);
 await page.waitForFunction(id => window.lab.frame.worldMap?.selected?.id === id,id);
 return page.evaluate(() => window.lab.frame.worldMap.guide);
}

try {
 const result = [];
 for (const {file,level,recommended} of cases) {
  const page = await browser.newPage({viewport:{width:1280,height:940}});
  const errors = [];
  try {
   page.on('pageerror',error => errors.push(error.message));
   const drive = waypointDriver(page,nodes);
   await page.goto(process.env.LAB_URL || 'http://127.0.0.1:8769/');
   await page.waitForFunction(() => window.lab?.frame);
   await page.locator('#importSave').setInputFiles(file);
   await drive.waitNode('fontaine-hub');
   assert.equal(await page.evaluate(() => window.lab.frame.progression.level),level);

   await drive.cross('fontaine-field');
   await drive.walk(1380);
   await page.waitForFunction(() => window.lab.frame.storyNearbyPortal?.to === 'natlan-entry');
   const gate = await page.evaluate(() => window.lab.frame.storyNearbyPortal);
   assert.equal(gate.available,false);
   assert.equal(gate.level,100);
   await page.keyboard.press('KeyF');
   assert.equal(await drive.node(),'fontaine-field');

   await page.keyboard.press('KeyM');
   const atlas = page.locator('#worldAtlas');
   await atlas.waitFor();
   await page.locator('#atlasRegion').selectOption('region-06');
   const guide = await inspectGuide(page,'natlan-hub');
   assert.equal(guide.status,'blocked');
   assert.equal(guide.requiredLevel,gate.level);
   assert.equal(guide.levelExpRemaining,gate.levelExpRemaining);
   assert.equal(guide.levelHunt.id,recommended);
   assert.equal(guide.levelHunt.region,'region-05');
   assert.ok(guide.levelHunt.level <= level);
   await atlas.screenshot({path:output+'/natlan-gate-lv'+level+'.png'});
   await page.locator('#atlasFirstBlocked').getByRole('button',{name:/の狩場.*への道順を見る/}).click();
   await page.waitForFunction(recommended => window.lab.frame.worldMap?.selected?.id === recommended,recommended);
   const training = await page.evaluate(() => window.lab.frame.worldMap);
   assert.equal(training.region,'region-05');
   assert.equal(training.guide.status,recommended==='fontaine-field'?'here':'ready');
   if (recommended!=='fontaine-field') assert.equal(training.guide.stops.at(-1).id,recommended);
   const trainingRoute = recommended==='fontaine-field'?[]:training.guide.stops.map(stop => [stop.id,stop.mode]);

   const arena = await inspectGuide(page,'deianeira-legend-lab');
   assert.equal(arena.status,'blocked');
   assert.equal(arena.levelHunt,undefined);
   assert.match(arena.stops.at(-1).questReason || arena.stops.at(-1).reason,/受注|報告/);
   assert.deepEqual(errors,[]);
   const sourceSha256 = createHash('sha256').update(await fs.readFile(file)).digest('hex');
   result.push({level,sourceSha256,required:guide.requiredLevel,remainingExp:guide.levelExpRemaining,
    recommended,trainingRoute,questGateExcludesRecommendation:true});
   console.log('Lv'+level+' recommends '+recommended);
  } finally {
   await page.close();
  }
 }
 await fs.writeFile(output+'/fontaine-level-guide-browser.json',JSON.stringify({cases:result},null,2)+'\n');
} finally {
 await browser.close();
}
