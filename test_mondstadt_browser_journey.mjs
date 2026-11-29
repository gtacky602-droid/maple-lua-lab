import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const output = process.env.LAB_TEST_OUTPUT || 'work/mondstadt-browser-journey';
await fs.mkdir(output, {recursive:true});
const graph = JSON.parse(await fs.readFile('content/story-graph.json', 'utf8'));
const nodes = Object.fromEntries(graph.nodes.map(node => [node.id,node]));
const browser = await chromium.launch({channel:'chrome'});
const page = await browser.newPage({viewport:{width:1200,height:900}});
page.setDefaultTimeout(15000);
const errors = [];
page.on('pageerror', error => errors.push(error.message));
const drive = waypointDriver(page,nodes);
const {accept,cross,report,waitNode,walk,changeHeight} = drive;
const row = id => page.locator(`[data-quest="${id}"]`);
const frame = () => page.evaluate(() => window.lab.frame);
const focus = () => page.evaluate(() => document.activeElement.blur());
const clock = page.locator('#playtestTiming');
const marks = [];
const hunts = [];
let stage = 'new adventure';

async function mark(id) {
 const {story,progression,kills,t,returns} = await frame();
 const entry = {id,node:story.node,luaSeconds:t,level:progression.level,
   totalExp:progression.total,questExp:progression.questXp,killExp:progression.killXp,kills,returns};
 marks.push(entry);
 console.log(id, entry.node, 'Lv'+entry.level, entry.totalExp+' EXP');
 return entry;
}

async function gather(x,y=480) {
 await walk(x);
 await changeHeight(y);
 await page.locator('#nearbyCargoGo').click();
}

async function track(id) {
 stage = id;
 console.log('starting', id);
 await accept(id);
 await row(id).getByRole('button',{name:'この依頼を追跡',exact:true}).click();
}

async function turnIn(id) {
 await report(id);
 await mark(id);
}

async function fightAt(x,id,path,value=true,{timeout=12000,optional=false}={}) {
 await focus();
 await page.keyboard.down('KeyJ');
 try {
  await walk(x);
  await page.waitForFunction(({id,path,value})=>{
   let result=window.lab.frame.story.quests[id];
   for (const key of path) result=result?.[key];
   return result===value;
  },{id,path,value},{timeout});
  return true;
 } catch (error) {
  if (!optional || error.name!=='TimeoutError') throw error;
  return false;
 } finally {
  await page.keyboard.up('KeyJ');
 }
}

async function gust(x,y) {
 await gather(x,x===742?310:145);
 await page.waitForFunction(()=>window.lab.frame.storyRoof?.flight);
 await page.waitForFunction(y=>{
  const f=window.lab.frame,a=f.actors.find(a=>a.id===f.active);
  return !f.storyRoof.flight && a.ground && a.y===y;
 },y);
}

async function returnToMondstadt() {
 await cross('mond-road');
 await cross('mond-town');
}

async function saveJourney() {
 const control=page.locator('#saveProgress');
 await control.click();
 await page.waitForFunction(()=>document.getElementById('saveStatus').textContent.includes('冒険を保存しました'));
 const gameDownload=page.waitForEvent('download');
 await page.locator('#exportSave').click();
 const gameSave=await fs.readFile(await (await gameDownload).path());
 await fs.writeFile(output+'/liyue-save.json',gameSave);
 return createHash('sha256').update(gameSave).digest('hex');
}

try {
 await page.goto(process.env.LAB_URL || 'http://127.0.0.1:8769/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.getByRole('button',{name:'本編ルートへ',exact:true}).click();
 await page.waitForFunction(()=>window.lab.frame.story.active && window.lab.frame.progression?.level===1);
 await waitNode('mond-town');
 const start=await mark('start');
 assert.equal(start.level,1);
 assert.equal(start.totalExp,0);
 await clock.locator('summary').click();
 await clock.getByRole('button',{name:'記録を開始',exact:true}).click();

 const amber='amber-join';
 await track(amber);
 await cross('mond-road');
 await page.keyboard.down('KeyJ');
 try {await walk(465)} finally {await page.keyboard.up('KeyJ')}
 await page.keyboard.press('KeyK');
 for (const x of [500,835,1080]) {
  if (await fightAt(x,amber,['count'],3,{timeout:2500,optional:true})) break;
 }
 assert.equal((await frame()).story.quests[amber].count,3);
 await gather(335);
 await gather(650,390);
 await gather(975);
 await fightAt(1165,amber,['count'],4);
 await cross('mond-town');
 await turnIn(amber);
 assert.equal((await frame()).storyJoined.amber,true);
 const bag=page.locator('details[data-playtest-activity="gear"]').first();
 await bag.locator('summary').click();
 await page.waitForFunction(()=>document.getElementById('playtestStatus').textContent.includes('装備整理'));
 assert(await page.locator('#inventoryStatus').isVisible());
 await bag.locator('summary').click();

 const old='mond-old-trail';
 await track(old);
 await cross('mond-road');
 await cross('mond-old-road');
 await cross('mond-old-ground');
 await gather(660);
 await page.waitForFunction(()=>window.lab.frame.story.quests['mond-old-trail'].inspected['wheel-ruts']);
 await cross('mond-hill');
 await fightAt(662,old,['count'],2);
 await returnToMondstadt();
 await turnIn(old);

 const tower='mond-watchtower-clear';
 await track(tower);
 await cross('mond-road');
 await cross('mond-hill');
 await cross('mond-watchtower');
 const beforeTower=(await frame()).progression.questXp;
 await fightAt(780,tower,['count'],1);
 assert.equal((await frame()).progression.questXp-beforeTower,5152);
 await cross('mond-restored-road');
 await cross('mond-town');
 await turnIn(tower);

 const rest='mond-rest-stop';
 await track(rest);
 await cross('mond-road');
 await cross('mond-roadside-rest');
 await fightAt(315,rest,['rest','defeated','mond-rest-slime']);
 await fightAt(758,rest,['rest','defeated','mond-rest-hilichurl']);
 await gather(515,392);
 await gather(750);
 await gather(925);
 await gather(1050);
 await returnToMondstadt();
 await turnIn(rest);

 const cave='mond-bennett-cave';
 await track(cave);
 await cross('mond-road');
 await cross('mond-hill');
 await cross('mond-bennett-ledge');
 await gather(270);
 await walk(590);
 await changeHeight(400);
 await changeHeight(315);
 await gather(1170,315);
 await walk(1100);
 await focus();
 await page.keyboard.down('KeyA');
 try {await page.waitForFunction(()=>window.lab.frame.storyCave?.falling)}
 finally {await page.keyboard.up('KeyA')}
 await waitNode('mond-bennett-depth');
 await gather(480);
 await cross('mond-old-ground');
 await cross('mond-old-road');
 await returnToMondstadt();
 await turnIn(cave);

 const roof='mond-windmill';
 await track(roof);
 await cross('mond-roof-route');
 await gather(329,395);
 await walk(498);
 await changeHeight(310);
 await gather(584,310);
 await gust(742,145);
 await gather(965,145);
 await gust(1045,112);
 await cross('mond-windmill-lookout');
 await gather(563);
 await cross('mond-town');
 await turnIn(roof);

 stage='Liyue level gate';
 await cross('mond-road');
 await cross('mond-border');
 await walk(1380);
 const gate=await frame();
 assert.equal(gate.storyNearbyPortal.to,'liyue-entry');
 assert.equal(gate.storyNearbyPortal.available,false);
 assert.ok(gate.progression.level<20);
 await page.keyboard.press('KeyF');
 await waitNode('mond-border');
 const closed=await mark('liyue-level-gate');
 await page.keyboard.press('KeyM');
 await page.locator('#worldAtlas').waitFor();
 await page.locator('#atlasLayer').selectOption('hunt');
 await page.locator('#atlasField').selectOption('sites-hunt-7137');
 await page.waitForFunction(()=>window.lab.frame.worldMap?.selected?.id==='sites-hunt-7137'
   && window.lab.frame.worldMap.guide?.status==='ready');
 const guide=(await frame()).worldMap.guide.stops.map(stop=>stop.id);
 assert.deepEqual(guide,['mond-wp-19','sites-hunt-7137']);
 await page.locator('#atlasClose').click();

 stage='hunting';
 while ((await frame()).progression.level<20) {
  await cross('mond-wp-19');
  await cross('sites-hunt-7137');
  await walk(455);
  const before=await mark('hunt-start');
  await page.locator('#auto').click();
  await page.waitForFunction(()=>window.lab.frame.auto);
  await page.waitForFunction(()=>{
   const f=window.lab.frame;
   return f.progression.level>=20 || f.actors.some(a=>a.hp<=50);
  },undefined,{timeout:20*60*1000});
  await page.locator('#auto').click();
  await page.waitForFunction(()=>!window.lab.frame.auto);
  const after=await mark('hunt-stop');
  const earned=after.killExp-before.killExp;
  assert.ok(earned>0,'Hunting yielded no EXP');
  hunts.push({luaSeconds:after.luaSeconds-before.luaSeconds,kills:after.kills-before.kills,exp:earned});
  if (after.level>=20) break;
  assert.equal(after.returns,0);
  await drive.warp('mond-road');
  await cross('mond-roadside-rest');
  await walk(990);
  let swappedAt;
  for (let member=0;member<2;member++) {
   const tea=page.getByRole('button',{name:'G：お茶を飲んで休む',exact:true});
   for (let cups=0;cups<4;cups++) {
    const {id,hp,maxhp}=await drive.actor();
    if (hp===maxhp) break;
    await tea.click();
    await page.waitForFunction(({id,hp})=>window.lab.frame.actors.find(a=>a.id===id).hp>hp,{id,hp});
   }
   const {id,hp,maxhp}=await drive.actor();
   assert.equal(hp,maxhp);
   if (member===0) {
    await focus();
    await page.keyboard.press('KeyE');
    await page.waitForFunction(id=>window.lab.frame.active!==id,id);
    swappedAt=(await frame()).t;
    await walk(990);
   }
  }
  await page.waitForFunction(t=>window.lab.frame.t>=t+.8,swappedAt);
  await focus();
  const active=(await frame()).active;
  await page.keyboard.press('KeyE');
  await page.waitForFunction(id=>window.lab.frame.active!==id,active);
  await mark('tea-recovery');
  await cross('mond-road');
  await cross('mond-border');
 }

 stage='Liyue Harbor';
 await cross('mond-wp-19');
 await cross('mond-border');
 await cross('liyue-entry');
 await cross('liyue-harbor');
 const harbor=await mark('liyue-harbor');
 assert.equal(harbor.level,20);
 assert.equal(harbor.returns,0);
 await clock.getByRole('button',{name:'記録を一時停止',exact:true}).click();
 const download=page.waitForEvent('download');
 await clock.getByRole('button',{name:'記録をJSONで保存',exact:true}).click();
 const timing=JSON.parse(await fs.readFile(await (await download).path(),'utf8'));
 assert.ok(Object.values(timing.totals).every(ms=>ms>0),JSON.stringify(timing.totals));
 assert.equal(Object.values(timing.totals).reduce((a,b)=>a+b,0),timing.elapsedMs);
 assert.deepEqual([...new Set(timing.segments.map(row=>row.band))].sort((a,b)=>a-b),[1,20]);
 await fs.writeFile(output+'/playtest-time.json',JSON.stringify(timing,null,2)+'\n');
 const saveSha256=await saveJourney();
 await page.locator('#game').screenshot({path:output+'/liyue-harbor.png'});
 await page.reload();
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#loadProgress').click();
 await waitNode('liyue-harbor');
 const restored=await frame();
 assert.equal(restored.progression.total,harbor.totalExp);
 for (const id of [amber,old,tower,rest,cave,roof]) {
  assert.equal(restored.story.quests[id].status,'complete');
  assert.equal(restored.story.quests[id].cycles,1);
 }
 assert.deepEqual(await page.evaluate(()=>
  JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1'))),timing);
 assert.deepEqual(errors,[]);
 const result={scope:'Fresh Lv1, headless Chrome, ordinary keyboard and UI actions, built-in auto battle for hunting',
   milestones:marks,hunt:{guide,gateToLevel20LuaSeconds:marks.findLast(row=>row.id==='hunt-stop').luaSeconds-closed.luaSeconds,
     sorties:hunts},
   totalWallMs:timing.elapsedMs,activityWallMs:timing.totals,bands:[1,20],saveSha256,restored:true,errors};
 await fs.writeFile(output+'/report.json',JSON.stringify(result,null,2)+'\n');
 console.log(JSON.stringify(result,null,2));
} catch (error) {
 const state=await frame().catch(()=>null);
 await fs.writeFile(output+'/failure.json',JSON.stringify({stage,error:String(error),marks,hunts,
   state:state && {story:state.story,progression:state.progression,actors:state.actors,
     storyNearbyPortal:state.storyNearbyPortal,storyCave:state.storyCave,storyRoof:state.storyRoof},errors},null,2));
 await page.screenshot({path:output+'/failure.png'}).catch(()=>{});
 throw error;
} finally {
 await browser.close();
}
