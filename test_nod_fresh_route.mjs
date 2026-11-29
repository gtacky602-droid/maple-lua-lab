import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const draft=process.env.DRAFT_BALANCE==='1';
const suffix=draft?'-draft':'';
const root=process.env.LAB_NOD_ROUTE_ROOT||'.';
const output=file=>path.join(root,'evidence',file);
const proof=JSON.parse(await fs.readFile(output(`nod-fresh-route${suffix}.json`),'utf8'));
const savePath=path.join(root,'work',`nod-fresh-route${suffix}`,'snow-ready-save.json');
const saveBytes=await fs.readFile(savePath);
const saved=JSON.parse(saveBytes);
const saveSha256=createHash('sha256').update(saveBytes).digest('hex');
const completed=frame=>Object.entries(frame.story.quests)
 .filter(([,quest])=>quest.status==='complete').map(([id])=>id).sort();
const start='nod-town',entry='snezhnaya-entry',town='snezhnaya-hub',road='snezhnaya-field',hunt='white-pass-cut';
const ticket='white-pass-ticket';
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1280,height:940}});
const drive=waypointDriver(page,nodes);
const atlas=page.locator('#worldAtlas');
const frame=()=>page.evaluate(()=>window.lab.frame);
const errors=[];
page.on('pageerror',error=>errors.push(error.message));

try {
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8970/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles(savePath);
 await drive.waitNode(start);
 const before=await frame();
 assert.equal(Boolean(before.fieldBalance),draft);
 assert.equal(before.progression.level,140);
 assert.equal(before.progression.total,saved.progression.total);
 for(const id of proof.completedQuests) assert.equal(before.story.quests[id].status,'complete');
 const importedQuestReports=completed(before);

 await page.locator('#game').click();
 await page.keyboard.press('KeyM');
 await atlas.waitFor();
 const hunts=['nod-field','nod-tide-scrapyard','nod-forest-outer',
  'nod-north-spruce-shelves','nod-west-frost-slope','winter-frontier-switchback'];
 assert.equal(await page.locator('#atlasRegion option[value="branch-08"]').count(),0);
 await page.locator('#atlasLayer').selectOption('hunt');
 for(const id of hunts){
  await page.locator('#atlasField').selectOption(id);
  await page.waitForFunction(id=>{
   const map=window.lab.frame.worldMap;
   return map?.layer==='hunt'&&map.selected?.id===id&&map.selected.huntKind==='field';
  },id);
  assert.equal((await frame()).worldMap.guide.status,'ready');
 }
 await page.locator('#atlasLayer').selectOption('all');
 await page.locator('#atlasRegion').selectOption('region-08');
 await page.waitForFunction(()=>window.lab.frame.worldMap?.region==='region-08');
 await page.locator('#atlasField').selectOption(town);
 await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,town);
 const {guide}=(await frame()).worldMap;
 const route=guide.stops.map(stop=>[stop.id,stop.mode]);
 assert.equal(guide.status,'ready');
 assert.deepEqual(route,[[entry,'walk'],[town,'walk']]);
 await atlas.screenshot({path:output(`nod-fresh-snezhnaya-atlas${suffix}.png`)});
 await page.keyboard.press('Escape');
 await atlas.waitFor({state:'hidden'});

 await drive.cross(entry);
 await drive.cross(town);
 const after=await frame();
 assert.equal(after.progression.level,140);
 assert.equal(after.progression.questXp,before.progression.questXp);
 const travelKillXp=after.progression.killXp-before.progression.killXp;
 assert(travelKillXp>=0);
 assert.equal(after.progression.total,before.progression.total+travelKillXp);
 assert.deepEqual(completed(after),importedQuestReports);
 const locked=page.locator(`[data-quest="${ticket}"][data-status="locked"]`);
 await locked.waitFor();
 assert.match(await locked.textContent(),/Lv141/);
 assert.equal(await locked.getByRole('button',{name:'受注',exact:true}).count(),0);
 await drive.cross(road);
 await drive.cross(hunt);
 assert.equal((await frame()).total,28);
 assert.deepEqual(errors,[]);

 await fs.writeFile(output(`nod-fresh-route-browser${suffix}.json`),JSON.stringify({
  importedLevel:before.progression.level,arrivalLevel:after.progression.level,route,hunts,
  saveSha256,sourceSha256:proof.sourceSha256,importedQuestReports:importedQuestReports.length,
  completedQuests:proof.completedQuests,nextChapter:{id:ticket,requiredLevel:141,availableHunt:hunt},
  travelKillXp,specialRegionExcluded:true,errors
 },null,2)+'\n');
 console.log('Chrome passed the earned Lv140 save, snow town guide, level-141 gate and reachable hunt.');
}finally {
 await browser.close();
}
