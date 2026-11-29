import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const previous=process.env.LAB_MONDSTADT_OUTPUT||'work/mondstadt-browser-journey-final';
const output=process.env.LAB_TEST_OUTPUT||'work/liyue-browser-journey';
const resume=process.env.LAB_LIYUE_RESUME==='1';
await fs.mkdir(output,{recursive:true});
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const read=async path=>JSON.parse(await fs.readFile(path,'utf8'));
const write=(name,value)=>fs.writeFile(output+'/'+name+'.json',JSON.stringify(value,null,2)+'\n');
const source=await fs.readFile(previous+'/liyue-save.json');
const sourceClock=await read(previous+'/playtest-time.json');
const sourceReport=await read(previous+'/report.json');
assert.equal(sha(source),sourceReport.saveSha256);
assert.equal(sourceClock.elapsedMs,sourceReport.totalWallMs);
const saved=resume?await read(output+'/resume.json'):null;
if (saved) assert.equal(saved.sourceSha256,sha(source));

const graph=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const harbor='liyue-harbor', field='liyue-field', quarry='liyue-quarry-post', wharf='liyue-wp-104';
const delivery='liyue-market-delivery', caravan='liyue-caravan-search', market='liyue-market-opening';
const crew='beidou-join', book='liyue-book-rescue', shortcut='liyue-hauling-shortcut', meal='liyue-harbor-meal';
const quests=[delivery,caravan,market,crew,book,shortcut,meal];
const mondstadtQuests=['amber-join','mond-old-trail','mond-watchtower-clear','mond-rest-stop','mond-bennett-cave','mond-windmill'];
const browser=await chromium.launch({channel:'chrome'});
const page=await browser.newPage({viewport:{width:1280,height:940}});
page.setDefaultTimeout(16000);
const drive=waypointDriver(page,nodes);
const {accept,report,walk,changeHeight,cross,waitNode,count}=drive;
const frame=()=>page.evaluate(()=>window.lab.frame);
const focus=()=>page.evaluate(()=>document.activeElement.blur());
const row=id=>page.locator(`[data-quest="${id}"]`);
const button=name=>page.getByRole('button',{name,exact:true});
const atlas=page.locator('#worldAtlas');
const clock=page.locator('#playtestTiming');
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
const milestones=saved?.milestones??[], sorties=saved?.sorties??[];
const guides=saved?.guides??{};
let stage='import Lv20 checkpoint', luaOffset=saved?.elapsedLua??0, segmentStart=0;
let purchased=saved?.purchased??0,eaten=saved?.eaten??0,weapon=saved?.weapon;
const marks={};
for(const entry of milestones) marks[entry.id]=entry;

async function mark(id) {
 const f=await frame();
 const entry={id,node:f.story.node,luaSeconds:Math.round((luaOffset+f.t-segmentStart)*100)/100,
  level:f.progression.level,totalExp:f.progression.total,questExp:f.progression.questXp,
  killExp:f.progression.killXp,kills:f.kills,returns:f.returns};
 milestones.push(entry);
 marks[id]=entry;
 console.log(id,entry.node,'Lv'+entry.level,entry.totalExp+' EXP');
 return entry;
}

async function download(control) {
 const downloaded=page.waitForEvent('download');
 await control.click();
 return fs.readFile(await (await downloaded).path());
}

async function saveGame(name) {
 const response=page.waitForResponse(res=>res.ok()&&new URL(res.url()).pathname==='/api/frame'
   &&res.request().postDataJSON()?.checkpoint);
 await page.locator('#saveProgress').click();
 await response;
 await page.waitForFunction(()=>document.getElementById('saveStatus').textContent.includes('冒険を保存しました'));
 const bytes=await download(page.locator('#exportSave'));
 await fs.writeFile(output+'/'+name+'.json',bytes);
 return sha(bytes);
}

async function checkpoint(id) {
 const last=await mark(id);
 assert.equal(last.node,harbor);
 await button('記録を一時停止').click();
 const file='checkpoint-'+id;
 const saveSha256=await saveGame(file);
 const clockBytes=await download(button('記録をJSONで保存'));
 await fs.writeFile(output+'/'+file+'-time.json',clockBytes);
 await write('resume',{sourceSha256:sha(source),saveSha256,clockSha256:sha(clockBytes),file,
  elapsedLua:last.luaSeconds,milestones,sorties,guides,purchased,eaten,weapon});
 await button('記録を再開').click();
}

async function track(id) {
 stage=id;
 console.log('starting',id);
 await accept(id);
 await row(id).getByRole('button',{name:'この依頼を追跡',exact:true}).click();
}

async function runQuest(id,play) {
 if((await frame()).story.quests[id]?.status==='complete')return;
 await track(id);
 await play();
 await report(id);
 if(id===delivery) {
  const panel=page.locator('#weaponPanel');
  await panel.locator('summary').click();
  const sword=panel.locator('[data-weapon="SW02"]');
  await sword.getByRole('button',{name:'旅人に装備',exact:true}).click();
  await page.waitForFunction(()=>window.lab.frame.weaponView.traveler==='SW02');
  await sword.getByRole('button',{name:'強化 80モラ',exact:true}).click();
  await page.waitForFunction(()=>window.lab.frame.weaponView.options.some(item=>item.id==='SW02'&&item.level===1));
  weapon={id:'SW02',level:1,cost:80};
  await panel.locator('summary').click();
 }
 await checkpoint(id);
}

async function actionAt(x,check,value) {
 await walk(x);
 await check();
 await page.locator('#nearbyCargoGo').click();
 await value();
}

async function attackDuring(task) {
 await focus();
 await hold('KeyJ',task);
}

async function hold(key,task) {
 await page.keyboard.down(key);
 try{await task()}finally{await page.keyboard.up(key)}
}

const questValue=(id,path,value=true)=>page.waitForFunction(({id,path,value})=>{
 let current=window.lab.frame.story.quests[id];
 for(const key of path)current=current?.[key];
 return current===value;
},{id,path,value});
const attackAt=(x,id,path,value=true)=>attackDuring(async()=>{await walk(x);await questValue(id,path,value)});
const nearClue=id=>page.waitForFunction(id=>window.lab.frame.storyNearbyClue?.id===id,id);
const nearBook=id=>page.waitForFunction(id=>window.lab.frame.storyNearbyBook?.id===id,id);
const collect=()=>page.locator('#nearbyCargoGo').click();

async function openMap(layer,region) {
 await focus();
 await page.keyboard.press('KeyM');
 await atlas.waitFor({state:'visible'});
 await page.locator('#atlasLayer').selectOption(layer);
 if(region){
  await page.locator('#atlasRegion').selectOption(region);
  await page.waitForFunction(region=>window.lab.frame.worldMap?.region===region,region);
 }
}

async function guide(id,key=id) {
 await page.locator('#atlasField').selectOption(id);
 await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,id);
 const result=(await frame()).worldMap.guide;
 guides[key]={status:result.status,reason:result.reason,stops:result.stops?.map(stop=>stop.id)};
 return result;
}

async function closeMap(){
 await page.locator('#atlasClose').click();
 await atlas.waitFor({state:'hidden'});
}

async function swap() {
 await focus();
 const active=(await frame()).active;
 await page.keyboard.press('KeyE');
 await page.waitForFunction(active=>window.lab.frame.active!==active,active);
 return (await frame()).t;
}

async function resupply() {
 let swappedAt;
 for(let member=0;member<2;member++){
  const initial=await drive.actor();
  if(initial.hp<initial.maxhp){
   await walk(925);
   for(let uses=0;uses<6;uses++){
    const actor=await drive.actor();
    if(actor.hp===actor.maxhp)break;
    const stock=(await frame()).storyCooking.stock;
    if(stock===0){
     await page.locator('#storyCooking').getByRole('button',{name:/^購入/}).click();
     await page.waitForFunction(()=>window.lab.frame.storyCooking?.stock>0);
     purchased++;
    }
    await button('食べる').click();
    await page.waitForFunction(({id,hp})=>window.lab.frame.actors.find(a=>a.id===id).hp>hp,actor);
    eaten++;
   }
   const healed=await drive.actor();
   assert.equal(healed.hp,healed.maxhp);
  }
  if(swappedAt!==undefined) await page.waitForFunction(at=>window.lab.frame.t>=at+.8,swappedAt);
  swappedAt=await swap();
 }
}

try {
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769/');
 await page.waitForFunction(()=>window.lab?.frame);
 if(saved){
  assert.equal(sha(await fs.readFile(output+'/'+saved.file+'.json')),saved.saveSha256);
  assert.equal(sha(await fs.readFile(output+'/'+saved.file+'-time.json')),saved.clockSha256);
 }
 await page.locator('#importSave').setInputFiles(saved?output+'/'+saved.file+'.json':previous+'/liyue-save.json');
 await waitNode(harbor);
 const start=await frame();
 assert.equal(start.progression.total,saved?milestones.at(-1).totalExp:sourceReport.milestones.at(-1).totalExp);
 assert.equal(start.progression.level,saved?milestones.at(-1).level:20);
 for(const id of mondstadtQuests) assert.equal(start.story.quests[id].status,'complete');
 await clock.locator('summary').click();
 await page.locator('#playtestImport').setInputFiles(saved?output+'/'+saved.file+'-time.json':previous+'/playtest-time.json');
 await button('記録を再開').waitFor();
 await button('記録を再開').click();
 segmentStart=(await frame()).t;
 if(!saved)await mark('start');

 if(!marks[delivery]) {
  await openMap('hunt');
  const blocked=await guide('liyue-quarry-scree','liyue-quarry-scree-at-lv20');
  assert.equal(blocked.reason,'必要Lv34');
  await closeMap();
 }

 await runQuest(delivery,async()=>{
  await walk(245);
  await button('荷札「鍋」を渡す').click();
  await count(delivery,1);
  await walk(615);
  await button('荷札「器」を渡す').click();
  await count(delivery,2);
  await cross('liyue-loading-yard');
  await attackAt(432,delivery,['delivery','guardCleared']);
  await walk(735);
  await changeHeight(380);
  await page.waitForFunction(()=>window.lab.frame.storyNearbyParcel?.name==='車輪の荷箱');
  await collect();
  await questValue(delivery,['delivery','recovered']);
  await cross(harbor);
  await walk(1050);
  await button('荷札「車輪」を渡す').click();
  await count(delivery,3);
 });

 await runQuest(caravan,async()=>{
  await cross('liyue-river-trail');
  await actionAt(680,()=>nearClue('cart-ruts'),()=>count(caravan,1));
  await cross(quarry);
  await actionAt(385,()=>nearClue('caravan'),()=>count(caravan,2));
  await attackAt(870,caravan,['count'],3);
  await cross(harbor);
 });

 await runQuest(market,async()=>{
  await cross(quarry);
  await walk(1370);
  await changeHeight(389);
  await changeHeight(305);
  await cross('liyue-quarry-storage');
  await walk(490);
  await changeHeight(397);
  await changeHeight(312);
  await actionAt(658,()=>nearClue('cart-latch'),()=>count(market,1));
  await walk(1070);
  await page.waitForFunction(()=>window.lab.frame.actors[window.lab.frame.active-1].y===480);
  const before=(await frame()).progression.questXp;
  await attackAt(1250,market,['count'],2);
  assert.equal((await frame()).progression.questXp-before,73057);
  await actionAt(1030,()=>nearClue('market-switch'),()=>count(market,3));
  await cross(harbor);
 });

 await runQuest(crew,async()=>{
  await cross('liyue-crux-wharf');
  for(const [x,y,label,n] of [[315,480,'桟橋の樽',1],[690,480,'岩場の木箱',2],[975,382,'足場の帆布',3]]){
   await walk(x);
   await changeHeight(y);
   const target=button('G：'+label+'を回収');
   await attackDuring(()=>target.waitFor());
   await target.click();
   await count(crew,n);
  }
  await changeHeight(480);
  await attackAt(250,crew,['count'],4);
  await cross(harbor);
 });

 await runQuest(book,async()=>{
  await cross(field);
  await actionAt(530,()=>nearBook('proof-sheet'),()=>count(book,1));
  await walk(820);
  await changeHeight(350);
  await nearBook('forked-tree');
  await collect();
  await page.waitForFunction(()=>window.lab.frame.storyNotice.includes('二股の木'));
  await count(book,1);
  await walk(1120);
  await page.waitForFunction(()=>window.lab.frame.actors[window.lab.frame.active-1].ground);
  await changeHeight(390);
  await nearBook('stone-arch');
  await collect();
  await count(book,2);
  await cross('liyue-book-camp');
  await attackAt(415,book,['book','defeated','liyue-book-scout-1']);
  await attackAt(1030,book,['book','defeated','liyue-book-scout-3']);
  await walk(840);
  await changeHeight(392);
  await attackAt(840,book,['book','defeated','liyue-book-scout-2']);
  await actionAt(1250,()=>nearBook('print-crate'),()=>count(book,4));
  await cross(field);
  await cross(harbor);
 });

 await runQuest(shortcut,async()=>{
  await walk(558);
  await changeHeight(350);
  await walk(570);
  await hold('Space',async()=>{
   await hold('KeyD',()=>page.waitForFunction(()=>window.lab.frame.actors[window.lab.frame.active-1].x>=760));
   await page.waitForFunction(()=>{
    const f=window.lab.frame,actor=f.actors[f.active-1];
    return actor.ground&&actor.y===300;
   });
  });
  await walk(855);
  await collect();
  await count(shortcut,1);
  await walk(1300);
  await collect();
  await count(shortcut,2);
  await cross(quarry);
  await walk(1535);
  await collect();
  await count(shortcut,3);
  await cross(harbor);
  await walk(875);
  await button('地上路を整備する').click();
  await count(shortcut,4);
  await walk(170);
  await button('G：作業場所を片付ける').click();
  await count(shortcut,5);
  await button('G：資材を職人に渡す').click();
  await count(shortcut,6);
 });

 if(!marks['inazuma-level-gate']){
  stage='Lv40 boarding gate';
  await cross('liyue-cart-road');
  await page.waitForFunction(()=>window.lab.frame.storyHaulCart?.route==='ground');
  await cross(field);
  await cross(harbor);
  await walk(720);
  const gate=(await frame()).storyNearbyPortal;
  assert.deepEqual([gate.to,gate.level,gate.available],['liyue-ferry',40,false]);
  await focus();
  await page.keyboard.press('KeyF');
  await page.waitForFunction(()=>window.lab.frame.story.node==='liyue-harbor');
  await mark('inazuma-level-gate');
 }

 await runQuest(meal,async()=>{
  await cross('liyue-river-trail');
  await walk(365);
  await button('G：川魚を集める').click();
  await count(meal,1);
  await cross(harbor);
  await cross('liyue-cliff-planks');
  await walk(510);
  await changeHeight(395);
  await changeHeight(305);
  await walk(560);
  await collect();
  await count(meal,2);
  await cross(harbor);
  await cross(field);
  await walk(270);
  await button('G：木陰のキノコを集める').click();
  await count(meal,3);
  await cross(harbor);
  await walk(925);
  await button('香草の香り').click();
  await count(meal,4);
 });

 if(!marks['lv38']){
  await openMap('hunt');
  const higher=await guide('sites-hunt-7218');
  assert.equal(higher.reason,'必要Lv38');
  assert.deepEqual(higher.stops.map(stop=>stop.id),[wharf,'sites-hunt-7218']);
  const available=await guide('liyue-quarry-scree');
  assert.equal(available.status,'ready');
  assert.deepEqual(available.stops.map(stop=>stop.id),[wharf,'liyue-quarry-scree']);
  await closeMap();
 }

 for(const [site,threshold] of [['liyue-quarry-scree',38],['sites-hunt-7218',40]]){
  stage=site;
  while((await frame()).progression.level<threshold){
   await resupply();
   await cross(wharf);
   await cross(site);
   assert.equal((await frame()).total,36);
   await walk(455);
   const before=await mark('hunt-start');
   await page.locator('#auto').click();
   await page.waitForFunction(()=>window.lab.frame.auto);
   await page.waitForFunction(({t,threshold})=>{
    const f=window.lab.frame;
    return f.progression.level>=threshold||f.t-t>=75||f.actors.some(a=>a.hp<=65);
   },{t:(await frame()).t,threshold},{timeout:120000});
   await page.locator('#auto').click();
   await page.waitForFunction(()=>!window.lab.frame.auto);
   const after=await mark('hunt-stop');
   const kills=after.kills-before.kills, exp=after.killExp-before.killExp;
   assert.ok(kills>0&&exp>0);
   assert.equal(after.returns,0);
   sorties.push({site,kills,exp,luaSeconds:Math.round((after.luaSeconds-before.luaSeconds)*100)/100});
   await cross(wharf);
   await cross(harbor);
   await checkpoint(after.level>=threshold?'lv'+threshold:'hunt-return-'+sorties.length);
  }
 }

 stage='ferry to Inazuma';
 await openMap('all','region-03');
 const route=await guide('inazuma-port');
 assert.equal(route.status,'ready');
 assert.deepEqual(route.stops.map(stop=>stop.id),['liyue-ferry','inazuma-port']);
 await page.locator('#atlasItineraryStops').getByText(/出航から30秒で着岸/).waitFor();
 await atlas.screenshot({path:output+'/ferry-guide.png'});
 await closeMap();
 await cross('liyue-ferry');
 const departed=(await frame()).t;
 assert.equal((await frame()).voyage.destination,'inazuma-port');
 await walk(900);
 const portAtSea=(await frame()).storyNearbyPortal;
 assert.deepEqual([portAtSea.to,portAtSea.available,portAtSea.reason],['inazuma-port',false,'到着待ち']);
 await page.waitForFunction(()=>window.lab.frame.story.node==='inazuma-port',undefined,{timeout:45000});
 const ferrySeconds=Math.round(((await frame()).t-departed)*10)/10;
 assert.ok(Math.abs(ferrySeconds-30)<.5,ferrySeconds);
 const arrived=await mark('inazuma-port');
 assert.equal(arrived.level,40);
 assert.equal(arrived.returns,0);
 assert.equal(arrived.totalExp,marks.lv40.totalExp);

 await button('記録を一時停止').click();
 const timing=JSON.parse(await download(button('記録をJSONで保存')));
 assert.equal(timing.startedAt,sourceClock.startedAt);
 for(const segment of sourceClock.segments.filter(segment=>segment.band===1)){
  assert.deepEqual(timing.segments.find(row=>row.band===segment.band&&row.node===segment.node),segment);
 }
 assert.deepEqual([...new Set(timing.segments.map(row=>row.band))].sort((a,b)=>a-b),[1,20,40]);
 assert.equal(Object.values(timing.totals).reduce((sum,ms)=>sum+ms,0),timing.elapsedMs);
 const activityWallMs=Object.fromEntries(Object.entries(timing.totals)
   .map(([kind,ms])=>[kind,ms-sourceClock.totals[kind]]));
 assert.ok(Object.values(activityWallMs).every(ms=>ms>0));
 await write('playtest-time',timing);
 const destinationSha256=await saveGame('inazuma-save');
 await page.locator('#game').screenshot({path:output+'/inazuma-port.png'});

 await page.reload();
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#loadProgress').click();
 await waitNode('inazuma-port');
 const restored=await frame();
 assert.equal(restored.progression.total,arrived.totalExp);
 for(const id of [...mondstadtQuests,...quests]){
  assert.equal(restored.story.quests[id].cycles,1,id);
  assert.equal(restored.story.quests[id].status,'complete',id);
 }
 assert.equal(restored.storyJoined.beidou,true);
 assert.equal(restored.weaponView.traveler,'SW02');
 assert.equal(restored.weaponView.options.find(item=>item.id==='SW02').level,1);
 assert.deepEqual(await page.evaluate(()=>JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1'))),timing);
 await accept('inazuma-moving-lantern');
 assert.deepEqual(errors,[]);
 const result={sourceSha256:sha(source),destinationSha256,
  scope:'Earned Chrome Lv20 save, normal keyboard and UI actions. Built-in auto battle for hunting.',
  resumedAfterFailure:resume,milestones,quests,hunting:{sorties,purchased,eaten},guides,
  weapon,ferrySeconds,wallMs:timing.elapsedMs-sourceClock.elapsedMs,activityWallMs,
  cumulativeWallMs:timing.elapsedMs,restored:true,firstInazumaQuestAvailable:true,errors};
 await write('report',result);
 console.log(JSON.stringify(result,null,2));
} catch(error){
 const f=await frame().catch(()=>null);
 await write('failure',{stage,error:String(error),milestones,sorties,errors,state:f&&{
  node:f.story.node,notice:f.storyNotice,quest:f.story.quests[stage],portal:f.storyNearbyPortal,
  actors:f.actors.map(({id,x,y,hp,maxhp})=>({id,x,y,hp,maxhp})),progression:f.progression}});
 await page.screenshot({path:output+'/failure.png'}).catch(()=>{});
 throw error;
} finally {
 await browser.close();
}
