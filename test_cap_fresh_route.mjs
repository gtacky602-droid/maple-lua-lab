import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const draft=process.env.DRAFT_BALANCE==='1';
const earned=process.argv.includes('--earned');
const stopover=process.argv.includes('--stopover');
const allRegionalSides=process.argv.includes('--all-regional-sides');
const campaignRoot=allRegionalSides?'work/campaign-all-regional-sides/':'';
const audit=process.env.LAB_CAP_AUDIT_DIR;
assert.ok(Number(earned)+Number(draft)+Number(stopover)+Number(Boolean(audit))+Number(allRegionalSides)<=1);
const suffix=draft?'-draft':'';
const output=audit||(stopover?'work/campaign-pace-cadence/stopover':earned?'work/earned-aurora-cap':`${campaignRoot}evidence`);
const file=earned||stopover||audit?`${output}/lv200-save.json`:`${campaignRoot}work/cap-fresh-route${suffix}/lv200-save.json`;
const bytes=await fs.readFile(file);
const saved=JSON.parse(bytes);
const sourceSha256=createHash('sha256').update(bytes).digest('hex');
const proofFile=stopover||audit?`${output}/pace.json`:earned?`${output}/lua.json`:`${output}/cap-fresh-route${suffix}.json`;
const proof=JSON.parse(await fs.readFile(proofFile,'utf8'));
if(audit)assert.equal(proof.saveSha256,sourceSha256);
const growthQuests=earned?['growth-light-release','growth-branch-visit','growth-light-echo',
 'growth-seven-strike','growth-next-goal']:proof.growthQuests;
const stopoverQuests=stopover?proof.stopover.restoredReports:[];
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1240,height:920}});
const drive=waypointDriver(page,nodes,{walkTimeout:22000});
const frame=()=>page.evaluate(()=>window.lab.frame);
const atlas=page.locator('#worldAtlas');
const status=page.locator('#progressionStatus');
const errors=[];
const station='white-pass-station',cap=proof.cap.node;
page.on('pageerror',error=>errors.push(error.message));

async function checkpoint() {
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.getElementById('saveStatus').textContent.includes('保存しました'));
 return page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
}

try{
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8971/');
 await page.waitForFunction(()=>window.lab?.frame);
 if(earned){
  await page.setViewportSize({width:390,height:844});
  await page.locator('#importSave').setInputFiles(`${output}/lv195-save.json`);
  await page.waitForFunction(()=>window.lab.frame.progression?.level===195);
  const almost=await frame();
  const meter=page.locator('#progressionMeter');
  await meter.waitFor();
  assert.deepEqual(await meter.evaluate(el=>[el.value,el.max]),[almost.progression.xp,almost.nextExp]);
  assert.ok(await status.evaluate(el=>el.getBoundingClientRect().right<=390&&el.scrollWidth<=el.clientWidth));
  await page.locator('#progressionPanel').screenshot({path:`${output}/near-cap-mobile.png`});
 }
 await page.locator('#importSave').setInputFiles(file);
 await drive.waitNode(station);
 await page.waitForFunction(()=>window.lab.frame.progression.level===200);
 const start=await frame();
 assert.equal(Boolean(start.fieldBalance),draft);
 assert.deepEqual(start.progression,saved.progression);
 if(audit){
  assert.equal(start.huntPaceTrial?.mode??'standard',proof.profile);
  const imported=await checkpoint();
  for(const key of ['inventory','weapons','endgame'])assert.deepEqual(imported[key],saved[key],key);
  assert.deepEqual(imported.story.quests,saved.story.quests);
 }
 assert.match(await status.textContent(),/共通Lv 200 MAX.*上限後のEXP.*累計EXP/);
 await page.locator('#progressionMeter').waitFor({state:'hidden'});
 for(const id of growthQuests)assert.equal(start.story.quests[id].status,'complete');
 for(const id of stopoverQuests)assert.equal(start.story.quests[id].status,'complete');
 let chapterReports;
 if(allRegionalSides){
  const chapterIds=graph.quests.filter(q=>/^Q-(MON|LIY|INA|SUM|FON|NAT|NOD|SNE)-[MS]\d{2}$/.test(q.designId||'')).map(q=>q.id);
  assert.equal(chapterIds.length,64);
  chapterReports=chapterIds.filter(id=>saved.story.quests[id]?.status==='complete').length;
  assert.equal(chapterReports,64);
  const journal=page.locator('#questJournal');
  await page.locator('#questFilter').selectOption('chapter:pending');
  await page.waitForFunction(()=>document.querySelector('#chapterProgress')?.textContent.includes('64 / 64件'));
  assert.equal(await journal.locator('[data-quest]').count(),0);
  await journal.screenshot({path:`${output}/regional-chapters-journal.png`});
 }
 if(earned){
  assert.ok(await status.evaluate(el=>el.getBoundingClientRect().right<=390&&el.scrollWidth<=el.clientWidth));
  await page.setViewportSize({width:1240,height:920});
 }

 await page.locator('#game').click();
 await page.keyboard.press('KeyM');
 await atlas.waitFor();
 await page.locator('#atlasLayer').selectOption('hunt');
 await page.locator('#atlasField').selectOption(cap);
 await page.waitForFunction(cap=>window.lab.frame.worldMap?.selected?.id===cap,cap);
 const {guide}=(await frame()).worldMap;
 assert.equal(guide.status,'ready');
 const route=guide.stops.map(s=>s.id);
 const previous=earned?JSON.parse(await fs.readFile('evidence/earned-postgame-ridge-browser.json','utf8')).guide.slice(0,-1):[];
 assert.deepEqual(route,[...previous,...proof.hunts.map(h=>h.node),cap]);
 await atlas.screenshot({path:`${output}/cap-fresh-atlas${suffix}.png`});
 await page.keyboard.press('Escape');
 await atlas.waitFor({state:'hidden'});
 for(const id of route)await drive.cross(id);
 if(draft||earned)await drive.walk(265);
 const atCap=await frame();
 assert.equal(atCap.story.node,cap);
 assert.equal(atCap.total,28);
 assert.equal(atCap.progression.level,200);
 await page.locator('#auto').click();
 await page.waitForFunction(total=>window.lab.frame.progression.total>total,atCap.progression.total);
 await page.locator('#auto').click();
 await page.waitForFunction(()=>!window.lab.frame.auto);
 await page.getByRole('button',{name:'拠点へ：雪原の終着駅',exact:true}).click();
 await drive.waitNode(station);
 const gained=(await frame()).progression;
 const delta=gained.total-atCap.progression.total;
 assert(delta>0);
 assert.equal(gained.xp,0);
 assert.equal(gained.level,200);
 assert.equal(gained.overflowXp-atCap.progression.overflowXp,delta);
 assert.equal(gained.baseXp-atCap.progression.baseXp,delta);
 assert.equal(gained.killXp-atCap.progression.killXp,delta);
 await page.locator('#progressionPanel').screenshot({path:`${output}/cap-fresh-exp${suffix}.png`});
 const last=await checkpoint();
 await page.reload();
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#loadProgress').click();
 await drive.waitNode(station);
 const restored=(await frame()).progression;
 assert.deepEqual(restored,gained);
 const reloaded=await checkpoint();
 assert.deepEqual(reloaded.inventory,last.inventory);
 assert.deepEqual(reloaded.weapons,last.weapons);
 assert.deepEqual(reloaded.story.quests,last.story.quests);
 if(audit){
  assert.deepEqual(reloaded.story.quests,saved.story.quests);
  assert.deepEqual(reloaded.weapons,saved.weapons);
  assert.deepEqual(reloaded.inventory.items.filter(item=>item.owner>0),saved.inventory.items.filter(item=>item.owner>0));
 }
 if(stopover){
  for(const id of stopoverQuests){
   assert.deepEqual(reloaded.story.quests[id],saved.story.quests[id],id);
  }
  const boss='original-rubble-sifter';
  assert.ok(saved.endgame.bosses[boss].clears>0);
  assert.deepEqual(reloaded.endgame.bosses[boss],saved.endgame.bosses[boss]);
 }
 const equippedItems=reloaded.inventory.items.filter(item=>item.owner>0).length;
 const completedQuests=Object.values(reloaded.story.quests).filter(q=>q.status==='complete').length;
 if(earned){
  for(const [id,quest] of Object.entries(saved.story.quests)){
   if(quest.status==='complete')assert.deepEqual(reloaded.story.quests[id],quest,id);
  }
  assert.ok(reloaded.story.visited[cap]);
  assert.equal((await frame()).actors[0].atk,proof.travelerAttack);
  assert.equal(reloaded.companion,saved.companion);
  await fs.writeFile(`${output}/complete.json`,JSON.stringify(reloaded)+'\n');
 }
 assert.deepEqual(errors,[]);
 await fs.writeFile(`${output}/cap-fresh-route-browser${suffix}.json`,JSON.stringify({
  sourceSha256,imported:start.progression,route,growthQuests,cap:restored,
  ...(allRegionalSides?{chapterReports}:{}),addedExp:delta,gameSaveReload:true,equippedItems,completedQuests,inventoryAndQuestsRestored:true,
  ...(earned?{mobileLevelMeter:true,travelersAttack:proof.travelerAttack,companion:reloaded.companion}:{}),
  ...(stopover?{stopoverQuests,clears:reloaded.endgame.bosses['original-rubble-sifter'].clears}:{}),
  ...(audit?{profile:proof.profile,importedEquipmentAndQuestRecordsMatch:true}:{}),errors
 },null,2)+'\n');
 console.log('Chrome passed the earned Lv200 save, all nine gates, post-cap EXP and reload.');
}finally{
 await browser.close();
}
