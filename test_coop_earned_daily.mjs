import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [output,clock]=process.argv.slice(2);
const read=async file=>JSON.parse(await fs.readFile(file,'utf8'));
const [oldDay,newDay]=await read(join(output,'clock.json'));
const {nodes}=await read('content/story-graph.json');
const main='daily-mond-safety',slime='daily-mond-slimes';
const saveKey='maple-lua-lab.checkpoint.v1';
const browser=await chromium.launch({headless:true,channel:'chrome'});
const errors=[];
const graph=Object.fromEntries(nodes.map(node=>[node.id,node]));
const frame=page=>page.evaluate(()=>window.lab.frame);
const count=(f,id)=>f.daily.activeSlots.find(row=>row.id===id)?.count;
const rewards=f=>({xp:f.progression.questXp,mora:f.mora});
const progress=f=>({main:count(f,main),slimes:count(f,slime)});

async function holdAllyFire(page){
 const button=page.locator('#allyFire');
 if(await button.getAttribute('aria-pressed')==='false')await button.click();
 await page.waitForFunction(()=>window.lab.frame.holdAllyFire);
}

async function start(name){
 const context=await browser.newContext({viewport:{width:1220,height:920}});
 const page=await context.newPage();
 page.on('pageerror',error=>errors.push(error.message));
 await page.goto(process.env.LAB_URL);
 await page.waitForFunction(()=>window.lab?.frame);
 const original=await frame(page);
 const path=join(output,name+'.json');
 const fixture=await read(path);
 await page.locator('#importSave').setInputFiles(path);
 await page.waitForFunction(old=>window.lab.frame.session!==old,original.session);
 const travel=waypointDriver(page,graph);
 await travel.waitNode('mond-town');
 assert.equal((await frame(page)).progression.level,200);
 await holdAllyFire(page);
 await travel.cross('mond-road');
 await page.locator('#coopPanel summary').click();
 return {page,travel,fixture};
}

async function attackSlime(player,x,goal){
 const {page,travel}=player;
 await travel.walk(x);
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.down('KeyJ');
 try {
  await page.waitForFunction(([id,n])=>window.lab.frame.daily.activeSlots.find(q=>q.id===id)?.count>=n,
   [slime,goal],{timeout:20000});
 } finally {
  await page.keyboard.up('KeyJ');
 }
 // Let the last normal attack resolve before the other player starts attacking.
 const {coop}=await frame(page);
 await page.waitForFunction(tick=>window.lab.frame.coop.tick>=tick+60,coop.tick);
}

async function openDaily(page){
 const board=page.locator('#dailyBoard');
 if(!await board.evaluate(el=>el.open))await board.locator('summary').click();
 return board;
}

async function save(player){
 const {page,fixture}=player;
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.getElementById('saveStatus').textContent.includes('冒険を保存しました'));
 const saved=await page.evaluate(key=>JSON.parse(localStorage.getItem(key)),saveKey);
 assert.deepEqual(saved.story.quests,fixture.story.quests);
 for(const key of ['fieldBosses','weeklyBosses','endgame','weapons'])assert.deepEqual(saved[key],fixture[key],key);
 return saved;
}

try {
 const [host,guest]=await Promise.all([start('host'),start('guest')]);
 const a=host.page,b=guest.page;
 await a.locator('#coopCreate').click();
 await a.waitForFunction(()=>window.lab.frame.coop?.code);
 const room=(await frame(a)).coop.code;
 await b.locator('#coopCode').fill(room);
 await b.locator('#coopJoin').click();
 for(const page of [a,b]){
  await page.waitForFunction(code=>window.lab.frame.coop.code===code&&window.lab.frame.coop.shared&&
   window.lab.frame.coop.peers.some(p=>p.online),room);
  assert.equal((await frame(page)).holdAllyFire,true);
  await openDaily(page);
  assert.ok(await page.locator('#dailyCoopCredit').isVisible());
 }
 const initial=await Promise.all([frame(a),frame(b)]);
 assert.ok(initial.every(f=>f.daily.period===oldDay));
 assert.notEqual(initial[0].daily.profile,initial[1].daily.profile);
 assert.deepEqual(initial.map(f=>count(f,slime)),[59,0]);
 assert.deepEqual(progress(initial[1]),{main:0,slimes:0});
 await guest.travel.walk(375);
 await attackSlime(host,435,60);
 const hostFinished=await frame(a);
 await b.waitForFunction(()=>window.lab.frame.coop.enemies.some(e=>e.hp===0));
 assert.ok(Math.abs((await guest.travel.actor()).x-(await host.travel.actor()).x)<210);
 assert.equal(count(await frame(b),slime),0);
 assert.equal(count(await frame(b),main),0);
 await attackSlime(guest,550,1);
 const afterBoth=await Promise.all([frame(a),frame(b)]);
 assert.deepEqual(progress(afterBoth[0]),progress(hostFinished));
 assert.ok(count(afterBoth[1],slime)>0&&count(afterBoth[1],main)>0);
 assert.ok(count(afterBoth[1],slime)<60);
 await a.locator('#dailyBoard').screenshot({path:join(output,'shared-board.png')});
 const [hostAfter,guestAfter]=afterBoth.map(progress);
 const guestSlot=afterBoth[1].coop.slot;
 const beforeReloadTick=afterBoth[1].coop.tick;

 await fs.writeFile(join(clock,'day1'),'');
 for(const page of [a,b])await page.waitForFunction(day=>window.lab.frame.daily.period===day,newDay);
 assert.deepEqual((await frame(a)).daily.carrySlots.map(row=>row.id),[slime]);
 assert.deepEqual((await frame(b)).daily.carrySlots,[]);
 await b.reload();
 await b.waitForFunction(([room,slot,day,tick])=>{
  const f=window.lab?.frame;
  return f?.coop?.code===room&&f.coop.slot===slot&&f.coop.shared&&f.coop.tick>tick&&f.daily.period===day;
 },[room,guestSlot,newDay,beforeReloadTick]);
 assert.deepEqual((await frame(b)).daily.carrySlots,[]);
 assert.deepEqual((await frame(b)).daily.usedSlots,{main:0,extra:0});
 await host.travel.warp('mond-town');
 await guest.travel.warp('mond-town');
 await openDaily(a);
 assert.ok(await a.locator('#dailyCoopCredit').isHidden());
 const carry=a.locator(`[data-daily-mode="carry"][data-daily-id="${slime}"]`);
 await carry.screenshot({path:join(output,'host-carry.png')});
 const before=await Promise.all([frame(a),frame(b)]);
 assert.ok(before.every(f=>f.coop.code===room&&f.coop.map==='mond-town'&&!f.coop.enemies.length));
 await carry.getByRole('button',{name:'報酬を受け取る'}).click();
 await a.waitForFunction(()=>window.lab.frame.daily.carrySlots.length===0);
 const after=await Promise.all([frame(a),frame(b)]);
 const reward={xp:after[0].progression.questXp-before[0].progression.questXp,mora:after[0].mora-before[0].mora};
 assert.deepEqual(reward,{xp:230,mora:195});
 assert.deepEqual(rewards(after[1]),rewards(before[1]));
 const [hostSave,guestSave]=await Promise.all([save(host),save(guest)]);
 assert.equal(hostSave.daily.paidXp,230);
 assert.equal(hostSave.daily.paidMora,195);
 assert.equal(guestSave.daily.paidXp,0);
 assert.equal(guestSave.daily.paidMora,0);
 assert.deepEqual(errors,[]);
 const result={
  players:2,distinctProfiles:true,sharedField:'mond-road',initialProgress:initial.map(progress),
  progressAfterBoth:[hostAfter,guestAfter],sameFieldBystanderReceivedNoProgress:true,
  guestAttackDidNotAdvanceHost:true,allyAttackHoldSurvivedJoining:true,carryBeforePayout:[1,0],guestReloadedSameSlot:true,
  hostReward:reward,guestReward:{xp:0,mora:0},bothCampaignsPreserved:true,
 };
 await fs.writeFile(join(output,'browser.json'),JSON.stringify(result,null,2)+'\n');
 console.log('Both players kept personal daily progress, carried rewards and reconnection state.');
} finally {
 await browser.close();
}
