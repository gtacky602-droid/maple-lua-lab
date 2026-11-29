import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const output = process.env.LAB_TEST_OUTPUT || 'work/nod-level-guide/browser';
const audit = process.env.LAB_NOD_AUDIT || 'work/nod-level-guide/earned';
const scenarios = [
 {
  file: process.env.LAB_NATLAN_LV100 || 'work/fontaine-browser-journey/natlan-save.json',
  start: 'natlan-hub', route: ['natlan-quarry-road','natlan-field','natlan-port'],
  gate: 'natlan-voyage', x: 720, level: 100, required: 120, target: 'natlan-voyage',
  region: 'region-06', recommendation: 'natlan-quarry-road',
 },
 ...[
  [process.env.LAB_NOD_LV120 || 'work/nod-level-guide/work/natlan-fresh-route/nod-save.json',120,'nod-field'],
  [audit+'/nod-north-spruce-shelves-entry.json',131,'nod-north-spruce-shelves'],
  [audit+'/nod-west-frost-slope-entry.json',133,'nod-west-frost-slope'],
  [audit+'/winter-frontier-switchback-entry.json',136,'winter-frontier-switchback'],
 ].map(([file,level,recommendation]) => ({
  file, level, recommendation, gate: 'snezhnaya-entry', x: 1380, required: 140,
  target: 'snezhnaya-hub', region: 'region-08',
 })),
];
await fs.mkdir(output,{recursive:true});
const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const browser=await chromium.launch({channel:'chrome'});
const results=[];

try {
 for (const scenario of scenarios) {
  const {file,start,route,gate,x,level,required,target,region,recommendation}=scenario;
  const bytes=await fs.readFile(file);
  const raw=JSON.parse(bytes);
  const save=raw.save??raw;
  const imported=raw.save?Buffer.from(JSON.stringify(save)+'\n'):bytes;
  const page=await browser.newPage({viewport:{width:1280,height:940}});
  const errors=[];
  try {
   page.on('pageerror',error=>errors.push(error.message));
   const drive=waypointDriver(page,nodes);
   const frame=()=>page.evaluate(()=>window.lab.frame);
   await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769/');
   await page.waitForFunction(()=>window.lab?.frame);
   await page.locator('#importSave').setInputFiles({name:'earned.json',mimeType:'application/json',buffer:imported});
   await page.waitForFunction(()=>document.querySelector('#saveStatus')?.textContent.includes('このブラウザにも保存しました'));
   assert.equal((await frame()).progression.level,level);
   if (start) assert.equal(await drive.node(),start);
   if (route) for (const id of route) await drive.cross(id);
   else if (await drive.node()!=='nod-town') await drive.warp('nod-town');
   const approach=await drive.node();
   await drive.walk(x);
   await page.waitForFunction(id=>window.lab.frame.storyNearbyPortal?.to===id,gate);
   const nearby=(await frame()).storyNearbyPortal;
   assert.equal(nearby.available,false);
   assert.equal(nearby.level,required);
   await page.keyboard.press('KeyF');
   assert.equal(await drive.node(),approach);

   await page.keyboard.press('KeyM');
   const map=page.locator('#worldAtlas');
   await map.waitFor();
   await page.locator('#atlasRegion').selectOption(region);
   await page.locator('#atlasField').selectOption(target);
   await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,target);
   const view=(await frame()).worldMap;
   assert.equal(view.guide.status,'blocked');
   assert.equal(view.guide.requiredLevel,required);
   assert.equal(view.guide.levelExpRemaining,nearby.levelExpRemaining);
   assert.equal(view.guide.levelHunt.id,recommendation);
   await map.screenshot({path:output+'/level-'+level+'.png'});
   const button=page.locator('#atlasFirstBlocked').getByRole('button',{name:/の狩場.*への道順を見る/});
   await button.click();
   await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,recommendation);
   const opened=(await frame()).worldMap;
   assert.equal(opened.region,view.guide.levelHunt.region);
   assert.equal(opened.guide.status,'ready');
   assert.equal(opened.guide.stops.at(-1).id,recommendation);
   assert.deepEqual(errors,[]);
   results.push({level,required,gate,recommendation,remainingExp:nearby.levelExpRemaining,
    route:opened.guide.stops.map(stop=>[stop.id,stop.mode]),
    sourceSha256:createHash('sha256').update(bytes).digest('hex')});
   console.log('Lv'+level+' recommends '+recommendation);
  } finally {
   await page.close();
  }
 }
 await fs.writeFile(output+'/nod-level-guide-browser.json',JSON.stringify({cases:results},null,2)+'\n');
} finally {
 await browser.close();
}
