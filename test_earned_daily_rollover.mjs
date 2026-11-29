import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [output, clock]=process.argv.slice(2);
const read=async path=>JSON.parse(await fs.readFile(path,'utf8'));
const [day0,day1,day2]=await read(join(output,'clock.json'));
const ready=join(output,'ready.json'), earned=await read(ready);
const {nodes}=await read('content/story-graph.json');
const main='daily-mond-safety', slime='daily-mond-slimes', partial='daily-liyue-route';
const cargo='daily-liyue-cargo';
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1280,height:950}});
const drive=waypointDriver(page,Object.fromEntries(nodes.map(node=>[node.id,node])));
const board=page.locator('#dailyBoard'), carry=page.locator('#dailyCarry');
const atlas=page.locator('#worldAtlas');
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
const wait=(fn,arg)=>page.waitForFunction(fn,arg,{timeout:20000});
const frame=()=>page.evaluate(()=>window.lab.frame);
const card=(mode,id)=>page.locator(`[data-daily-mode="${mode}"][data-daily-id="${id}"]`);
const button=(mode,id,name)=>card(mode,id).getByRole('button',{name});
const active=async()=>Object.fromEntries(Object.values((await frame()).daily.activeSlots).map(row=>[row.id,row.count]));
const rewards=f=>({xp:f.progression.questXp,mora:f.mora});
const difference=(a,b)=>({xp:b.xp-a.xp,mora:b.mora-a.mora});

async function showBoard(){
 if(!await board.evaluate(el=>el.open))await board.locator('summary').click();
}

async function importEarned(){
 const {session}=await frame();
 await page.locator('#importSave').setInputFiles(ready);
 await wait(old=>window.lab?.frame.session!==old,session);
 await drive.waitNode('mond-town');
}

async function save(){
 await page.locator('#saveProgress').click();
 await wait(()=>document.getElementById('saveStatus').textContent.includes('冒険を保存しました'));
 return page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
}

async function verifyClaim(mode,id){
 const before=await frame();
 const row=before.daily[mode+'Slots'].find(q=>q.id===id);
 await button(mode,id,'報酬を受け取る').click();
 await wait(({mode,id})=>{
  const remaining=window.lab.frame.daily[mode+'Slots'];
  return mode==='carry'?!Object.values(remaining).some(q=>q.id===id):remaining.some(q=>q.id===id&&q.claimed);
 },{mode,id});
 const delta=difference(rewards(before),rewards(await frame()));
 assert.deepEqual(delta,{xp:row.xp,mora:row.mora});
 return delta;
}

try{
 await page.goto(process.env.LAB_URL);
 await wait(()=>window.lab?.frame);
 await importEarned();
 const start=await frame();
 assert.equal(start.daily.period,day0);
 assert.deepEqual(start.daily.usedSlots,{main:1,extra:2});
 assert.deepEqual(await active(),{[main]:200,[slime]:60,[partial]:earned.daily.ledger.activeSlots[2].count});
 await drive.cross('mond-road');
 await showBoard();
 assert.ok(await button('active',main,'報酬を受け取る').isDisabled());
 await button('active',main,/帰り道を見る/).click();
 await wait(()=>window.lab.frame.worldMap?.selected?.id==='mond-town');
 assert.equal((await frame()).worldMap.guide.stops.at(-1).id,'mond-town');
 await page.locator('#atlasClose').click();
 await atlas.waitFor({state:'hidden'});
 await drive.cross('mond-town');
 const afterWalk=rewards(await frame());
 const mainReward=await verifyClaim('active',main);
 await drive.warp('liyue-harbor');
 await card('offer',cargo).waitFor();
 for(const id of [cargo,'daily-liyue-treasure-hoarders']){
  assert.ok(await button('offer',id,'受注').isDisabled());
  assert.match(await card('offer',id).textContent(),/今日の枠は使用済み/);
 }
 assert.equal((await frame()).daily.period,day0);

 await fs.writeFile(join(clock,'day1'),'');
 await wait(day=>window.lab.frame.daily?.period===day,day1);
 await card('carry',slime).waitFor();
 const rollover=await frame();
 assert.deepEqual(rollover.daily.usedSlots,{main:0,extra:0});
 assert.deepEqual(rollover.daily.carrySlots.map(q=>q.id),[slime]);
 assert.deepEqual(await active(),{});
 assert.equal((await carry.locator('h2').textContent()).trim(),'前日からの未受取（12月1日 04:00まで）');
 await button('offer',cargo,'受注').click();
 await wait(id=>window.lab.frame.daily.activeSlots.some(q=>q.id===id),cargo);
 assert.deepEqual((await frame()).daily.usedSlots,{main:1,extra:0});
 assert.ok(await button('carry',slime,'報酬を受け取る').isDisabled());
 await button('carry',slime,/帰り道を見る/).click();
 await wait(()=>window.lab.frame.worldMap?.selected?.id==='mond-town');
 await page.locator('#atlasClose').click();
 await atlas.waitFor({state:'hidden'});
 await drive.warp('mond-town');
 await page.setViewportSize({width:390,height:844});
 const box=await carry.boundingBox();
 assert.ok(box&&box.x>=0&&box.x+box.width<=390);
 await carry.screenshot({path:join(output,'carry-mobile.png')});
 await page.setViewportSize({width:1280,height:950});
 const carryReward=await verifyClaim('carry',slime);
 await carry.waitFor({state:'hidden'});
 const settled=rewards(await frame());
 assert.deepEqual(settled,{
  xp:afterWalk.xp+mainReward.xp+carryReward.xp,
  mora:afterWalk.mora+mainReward.mora+carryReward.mora,
 });
 const saved=await save();
 assert.equal(saved.daily.ledger.earnedXp,mainReward.xp+carryReward.xp);
 assert.equal(saved.daily.ledger.earnedMora,mainReward.mora+carryReward.mora);
 assert.deepEqual(saved.story.quests,earned.story.quests);
 for(const key of ['fieldBosses','weeklyBosses','endgame','weapons'])assert.deepEqual(saved[key],earned[key],key);
 await page.reload();
 await wait(()=>window.lab?.frame);
 const {session}=await frame();
 await page.locator('#loadProgress').click();
 await wait(old=>window.lab.frame.session!==old,session);
 await drive.waitNode('mond-town');
 assert.deepEqual(rewards(await frame()),settled);
 assert.deepEqual(await active(),{[cargo]:0});

 await importEarned();
 const olderRestore={
  xp:earned.progression.questXp+mainReward.xp+carryReward.xp,
  mora:earned.mora+mainReward.mora+carryReward.mora,
 };
 assert.deepEqual(rewards(await frame()),olderRestore);
 assert.deepEqual(await active(),{[cargo]:0});
 assert.deepEqual(Object.values((await frame()).daily.carrySlots),[]);
 await fs.writeFile(join(clock,'day2'),'');
 await wait(day=>window.lab.frame.daily?.period===day,day2);
 assert.deepEqual((await frame()).daily.usedSlots,{main:0,extra:0});
 assert.deepEqual(rewards(await frame()),olderRestore);
 assert.deepEqual(errors,[]);
 const result={
  mainReward,carryReward,
  globalLimitAcrossRegions:true, carriesCompletedUnclaimedOnly:true, newMainAndPreviousRewardCoexist:true,
  dashboardShowsDeadlineJst:'2026-12-01T04:00:00+09:00', returnGuideAtWrongHub:true,
  mobileAt390px:true, browserReloadAndOlderSavePreserveSettledRewards:true, nextDaySlotsClear:true,
  permanentReportsAndBossRecordsPreserved:true, journeys:drive.journeys,
 };
 await fs.writeFile(join(output,'browser.json'),JSON.stringify(result,null,2)+'\n');
 console.log('Earned dailies: shared slots, carry deadline, two rewards and reload verified');
}catch(error){
 console.error(await page.evaluate(()=>{
  const f=window.lab?.frame;
  return {node:f?.story?.node,day:f?.daily?.period,used:f?.daily?.usedSlots,saveStatus:document.getElementById('saveStatus')?.textContent};
 }));
 throw error;
}finally{
 await browser.close();
}
