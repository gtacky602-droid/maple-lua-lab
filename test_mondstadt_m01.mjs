import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';

const browser=await chromium.launch({headless:true,channel:'chrome'});
const context=await browser.newContext({viewport:{width:1200,height:900}});
const page=await context.newPage();
const output = process.env.LAB_TEST_OUTPUT || 'evidence';
await fs.mkdir(output, {recursive:true});
const withClock = process.argv.includes('--playtest-timing');
const timing = page.locator('#playtestTiming');
const storedTiming = (tab=page) => tab.evaluate(() => JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1')));
let clockProof;
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
page.setDefaultTimeout(12000);
const quest=page.locator('[data-quest="amber-join"]');
const canvas=page.locator('#game');
const frame=()=>page.evaluate(()=>window.lab.frame);
const count=async()=>(await frame()).story.quests['amber-join'].count;
const recovered=async()=>Object.keys((await frame()).story.quests['amber-join'].recovered);
const gate=name=>page.getByRole('button',{name:'門：'+name+' Lv1',exact:true});
const current=()=>page.evaluate(()=>window.lab.frame.actors[window.lab.frame.active-1]);

async function focusPlayfield(){
 await canvas.scrollIntoViewIfNeeded();
 await canvas.click();
}

async function walk(x,{attack=false}={}){
 const actor=await current();
 if(Math.abs(actor.x-x)<10)return;
 await focusPlayfield();
 const east=actor.x<x,key=east?'KeyD':'KeyA';
 if(attack)await page.keyboard.down('KeyJ');
 await page.keyboard.down(key);
 try{
  await page.waitForFunction(({x,east})=>{
   const f=window.lab.frame,a=f.actors[f.active-1];
   return east?a.x>=x-7:a.x<=x+7;
  },{x,east});
 }finally{
  await page.keyboard.up(key);
  if(attack)await page.keyboard.up('KeyJ');
 }
}

async function fightUntil(needed,timeout=2500){
 await focusPlayfield();
 await page.keyboard.down('KeyJ');
 try{
  await page.waitForFunction(n=>window.lab.frame.story.quests['amber-join'].count>=n,needed,{timeout});
  return true;
 }catch(error){
  if(error.name!=='TimeoutError')throw error;
  return false;
 }finally{await page.keyboard.up('KeyJ')}
}

async function collect(id){
 if(id!=='toolbox')await focusPlayfield();
 await page.waitForFunction(id=>window.lab.frame.storyNearbyCargo?.id===id,id);
 const button=page.locator('#nearbyCargoGo');
 assert.equal(await button.isVisible(),true);
 if(id==='toolbox')await button.click();
 else await page.keyboard.press('KeyG');
 await page.waitForFunction(id=>window.lab.frame.story.quests['amber-join'].recovered[id],id);
}

try{
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.getByRole('button',{name:'本編ルートへ',exact:true}).click();
 if(withClock){
  await page.waitForFunction(()=>window.lab.frame.story.active);
  await timing.locator('summary').click();
  assert.equal(await storedTiming(),null);
  await timing.getByRole('button',{name:'記録を開始',exact:true}).click();
  assert.equal(await timing.locator('#playtestToggle').innerText(),'記録を一時停止');
 }
 await quest.getByRole('button',{name:'この依頼を追跡',exact:true}).click();
 assert.match(await quest.innerText(),/配達は、スライム待ち！.*アンバー/s);
 await quest.getByRole('button',{name:'受注',exact:true}).click();
 await quest.filter({hasText:'進行中'}).waitFor();
 if(withClock){
  await page.waitForFunction(()=>document.getElementById('playtestStatus').textContent.includes('会話・依頼'));
  await page.waitForFunction(()=>JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1')).totals.quest>0);
  // Headless Chrome keeps test pages visible. Exercise the browser visibility event explicitly.
  await page.evaluate(()=>{
   Object.defineProperty(document,'hidden',{configurable:true,value:true});
   document.dispatchEvent(new Event('visibilitychange'));
  });
  const hiddenAt=(await storedTiming()).elapsedMs;
  await page.waitForTimeout(1200);
  assert.equal((await storedTiming()).elapsedMs,hiddenAt);
  await page.evaluate(()=>{
   delete document.hidden;
   document.dispatchEvent(new Event('visibilitychange'));
  });
  await focusPlayfield();
  await page.keyboard.press('KeyP');
  await page.waitForFunction(()=>window.lab.frame.paused&&document.getElementById('playtestStatus').textContent==='待機中');
  const firstDownload = page.waitForEvent('download');
  await timing.getByRole('button',{name:'記録をJSONで保存',exact:true}).click();
  const paused = JSON.parse(await fs.readFile(await (await firstDownload).path(),'utf8'));
  await page.waitForTimeout(1100);
  const nextDownload=page.waitForEvent('download');
  await timing.getByRole('button',{name:'記録をJSONで保存',exact:true}).click();
  assert.deepEqual(JSON.parse(await fs.readFile(await (await nextDownload).path(),'utf8')),paused);
  await focusPlayfield();
  await page.keyboard.press('KeyP');
  await page.waitForFunction(()=>!window.lab.frame.paused);
 }
 await page.waitForFunction(()=>document.querySelector('#trackedSurveyPoint').href.includes('hunt=amber-join'));
 const hunt=await browser.newPage();
 await hunt.goto(await page.locator('#trackedSurveyPoint').evaluate(link=>link.href));
 await hunt.waitForFunction(()=>window.mapArt?.ready);
 const slimes=await hunt.evaluate(()=>mapArt.placements.map(e=>e.species).sort());
 assert.deepEqual(slimes,[...Array(6).fill('hydro-slime-reference'),...Array(5).fill('pyro-slime-reference')]);
 await hunt.locator('#dailyTargetPreview a').click();
 await hunt.waitForFunction(()=>window.mapArt?.ready&&mapArt.count===16);
 await hunt.close();
 await walk(1330);
 await gate('モンド・南の街道').click();
 await page.waitForFunction(()=>window.lab.frame.story.node==='mond-road');
 assert.equal(await page.locator('#nearbyCargo').isVisible(),false);
 await walk(465,{attack:true});
 await focusPlayfield();
 await page.keyboard.press('KeyK');
 for(const x of [500,835,1080]){
  if(await count()===3)break;
  await walk(x,{attack:true});
  if(await fightUntil(3))break;
 }
 assert.equal(await count(),3);
 assert.match(await page.locator('#trackedQuestText').innerText(),/荷物を回収/);

 await walk(335);
 await collect('basket');
 await page.waitForFunction(()=>{
  const link=document.querySelector('#trackedSurveyPoint');
  return !link.hidden&&new URL(link.href).searchParams.get('recovered')==='basket';
 });
 const preview=await browser.newPage();
 await preview.goto(await page.locator('#trackedSurveyPoint').evaluate(link=>link.href));
 await preview.waitForFunction(()=>window.mapArt?.ready);
 assert.equal(await preview.locator('#surveyPointNote').getAttribute('data-worksite'),'toolbox');
 await preview.close();
 await walk(650);
 assert.equal((await current()).y,480);
 assert.equal(await page.locator('#nearbyCargo').isVisible(),false);
 await focusPlayfield();
 await page.keyboard.down('Space');
 try{
  await page.waitForFunction(()=>window.lab.frame.actors[window.lab.frame.active-1].y===390);
 }finally{await page.keyboard.up('Space')}
 await page.waitForFunction(()=>window.lab.frame.storyNearbyCargo?.id==='toolbox');
 await page.locator('.game').screenshot({path:output+'/mondstadt-m01-cargo.png'});
 await collect('toolbox');
 await walk(975);
 await page.waitForFunction(()=>window.lab.frame.actors[window.lab.frame.active-1].ground);
 await collect('crate');
 assert.equal((await recovered()).length,3);
 assert.ok(!(await frame()).story.discovered.golden);
 await page.waitForFunction(()=>document.querySelector('#trackedQuestText').textContent.includes('赤い布'));

 const pursuit=await browser.newPage();
 await pursuit.goto(await page.locator('#trackedSurveyPoint').evaluate(link=>link.href));
 await pursuit.waitForFunction(()=>window.mapArt?.ready);
 assert.equal(await pursuit.locator('#liveSubject').inputValue(),'mond-road-1');
 const target=await pursuit.evaluate(()=>mapArt.placements.find(p=>p.id==='mond-road-1'));
 assert.equal(target.x,1210);
 assert.equal(target.cloth.length,4);
 await pursuit.close();
 await walk(1165,{attack:true});
 assert.ok(await fightUntil(4,7500));
 await page.waitForSelector('[data-quest="amber-join"][data-status="ready"]');
 assert.equal(await quest.getByRole('button',{name:'報告',exact:true}).isEnabled(),false);
 await walk(104);
 await gate('モンド・城門広場').click();
 await page.waitForFunction(()=>window.lab.frame.story.node==='mond-town');
 const before=await frame();
 assert.match(await quest.innerText(),/仮報酬 76EXP \/ 100モラ/);
 await quest.getByRole('button',{name:'報告',exact:true}).click();
 await page.waitForSelector('[data-quest="amber-join"][data-status="complete"]');
 const reported=await frame();
 assert.equal(reported.mora-before.mora,100);
 assert.equal(reported.progression.questXp-before.progression.questXp,76);
 assert.equal(reported.storyJoined.amber,true);
 assert.match(await quest.innerText(),/アンバー加入済み/);
 if(withClock){
  await page.getByText('聖遺物バッグ・5部位装備',{exact:true}).click();
  await page.getByRole('button',{name:'教材で装備を比較',exact:true}).click();
  await page.waitForFunction(()=>document.getElementById('artifactPreview').textContent.includes('装備中'));
  await page.waitForFunction(()=>document.getElementById('playtestStatus').textContent.includes('装備整理'));
  await page.waitForFunction(()=>JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1')).totals.gear>=1500);
  await timing.getByRole('button',{name:'記録を一時停止',exact:true}).click();
  const first=await storedTiming();
  assert.ok(Object.values(first.totals).every(ms=>ms>0),JSON.stringify(first));
  assert.equal(first.elapsedMs,Object.values(first.totals).reduce((a,b)=>a+b,0));
  assert.ok(first.segments.some(r=>r.node==='mond-town'&&r.milliseconds.quest>0&&r.milliseconds.gear>0));
  assert.ok(first.segments.some(r=>r.node==='mond-road'&&r.milliseconds.combat>0));
  clockProof={first,visibilityEventExcludedTime:true,gamePauseExcludedTime:true,gearPanelRecognized:true};
 }
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存しました'));
 await page.reload();
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#loadProgress').click();
 await page.waitForFunction(()=>window.lab.frame.storyJoined.amber);
 assert.deepEqual((await frame()).story.quests['amber-join'].recovered,{basket:true,toolbox:true,crate:true});
 assert.equal((await frame()).mora,reported.mora);
 if(withClock){
  assert.deepEqual(await storedTiming(),clockProof.first);
  await timing.locator('summary').click();
  await timing.getByRole('button',{name:'記録を再開',exact:true}).click();
  await timing.locator('#playtestActivity').selectOption('quest');
  await page.waitForFunction(first=>JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1')).totals.quest>first,clockProof.first.totals.quest);
  await timing.getByRole('button',{name:'記録を一時停止',exact:true}).click();
  const continued=await storedTiming();
  assert.equal(continued.startedAt,clockProof.first.startedAt);
  assert.ok(continued.elapsedMs>clockProof.first.elapsedMs);
  const downloadPromise=page.waitForEvent('download');
  await timing.getByRole('button',{name:'記録をJSONで保存',exact:true}).click();
  const download=await downloadPromise, savedFile=output+'/playtest-record.json';
  await download.saveAs(savedFile);
  assert.deepEqual(JSON.parse(await fs.readFile(savedFile,'utf8')),continued);
  const newTab=await browser.newPage();
  await newTab.goto(page.url());
  assert.equal(await storedTiming(newTab),null);
  await newTab.locator('#playtestTiming summary').click();
  await newTab.locator('#playtestImport').setInputFiles(savedFile);
  await newTab.waitForFunction(at=>JSON.parse(sessionStorage.getItem('maple-lab.playtest-time.v1'))?.startedAt===at,continued.startedAt);
  assert.deepEqual(await storedTiming(newTab),continued);
  await newTab.locator('#playtestImport').setInputFiles({name:'incorrect.json',mimeType:'application/json',buffer:Buffer.from('{"version":1}')});
  await newTab.waitForFunction(()=>document.getElementById('playtestStatus').textContent.includes('記録JSONを選んで'));
  assert.deepEqual(await storedTiming(newTab),continued);
  await newTab.close();
  await page.bringToFront();
  await timing.screenshot({path:output+'/playtest-timing.png'});
  clockProof={...clockProof,continued,reloadPreserved:true,importedInNewTab:true,rejectedInvalidRecord:true};
 }
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.setViewportSize({width:390,height:844});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 if(withClock){
  const box=await timing.boundingBox();
  assert.ok(box.x+box.width<=390);
  await timing.screenshot({path:output+'/playtest-timing-mobile.png'});
 }
 assert.deepEqual(errors,[]);
 await fs.writeFile(output+'/mondstadt-m01-browser.json',JSON.stringify({
  errors,protectedCargoBeforeCombat:true,usedJump:true,cargoRecovery:['keyboard G','nearby button'],
  actualCombat:true,crateDoesNotDiscoverHiddenEntrance:true,finishedAtTown:true,amberJoined:true,
  reward:{mora:100,xp:76},saveRestored:true,mobileWidth:true,...(clockProof?{clockProof}:{})
 },null,2)+'\n');
 console.log('Mondstadt M01: moving, actual combat, jumping, cargo, report, and save passed');
}catch(error){
 console.error(await page.evaluate(()=>{
  const f=window.lab?.frame;
  return {node:f?.story?.node,actor:f?.actors[f.active-1],quest:f?.story?.quests['amber-join'],
          nearbyCargo:f?.storyNearbyCargo,notice:f?.storyNotice,focused:document.activeElement?.tagName};
 }));
 throw error;
}finally{await browser.close()}
