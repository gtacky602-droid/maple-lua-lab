import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {compareFieldRectTransfer} from './tools/browser_rect_transfer.mjs';
import {captureNumberedFieldWarning,verifySumeruBossGuide} from './tools/browser_waypoint_test.mjs';

const earned=process.argv.includes('--earned');
const source=process.env.SUMERU_FIELD_SAVES||'work/earned-sumeru-baptist';
const output=process.env.SUMERU_FIELD_OUTPUT||(earned?source:'evidence');
const packedTrials={};
await fs.mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1200,height:910}});
const canvas=page.locator('#game'), prefix='baptist-field';
const id='boss-22100501', arena='baptist-field-sanctuary', quest='baptist-commission';
const {killXp}=JSON.parse(await fs.readFile('evidence/baptist-field-lua.json','utf8'));
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
page.setDefaultTimeout(20000);
const frame=()=>page.evaluate(()=>window.lab.frame);

async function walk(x){
 const f=await frame(),east=f.actors[f.active-1].x<x,key=east?'KeyD':'KeyA';
 await canvas.click();
 await page.keyboard.down(key);
 try{
  await page.waitForFunction(({x,east})=>{
   const f=window.lab.frame,a=f.actors[f.active-1];
   return east?a.x>=x-7:a.x<=x+7;
  },{x,east});
 }finally{await page.keyboard.up(key)}
}

async function gate(x,node){
 await walk(x);
 await page.waitForFunction(node=>{
  const p=window.lab.frame.storyNearbyPortal;
  return p?.to===node&&p.available;
 },node);
 await page.keyboard.press('KeyF');
 await page.waitForFunction(node=>window.lab.frame.story.node===node,node);
}

async function pause(value){
 await canvas.click();
 await page.keyboard.press('KeyP');
 await page.waitForFunction(value=>window.lab.frame.paused===value,value);
}

async function fight(){
 await page.evaluate(earned=>{
  const held=new Set(),moves=new Set(),dodges=new Set(),recoveries=new Set();
  const warnings={FIB01:[84,132],FIB02:[104,146,188],FIB03:[116,152,188]};
  let prior='',lastTick=-1,used=new Set();
  const start=window.lab.frame.t;
  function hold(code,on){
   if(on===held.has(code))return;
   if(on)held.add(code);else held.delete(code);
   window.dispatchEvent(new KeyboardEvent(on?'keydown':'keyup',{code,bubbles:true,cancelable:true}));
  }
  function control(){
   const f=window.lab.frame,b=f.fieldBoss,a=f.actors[f.active-1];
   if(!b||b.phase==='respawn'||f.returns>0||f.t-start>130){
    for(const code of [...held])hold(code,false);
    window.baptistFieldResult={seconds:+(f.t-start).toFixed(2),moves:[...moves],recoveries:[...recoveries],dodgeWindows:dodges.size,finished:b?.phase==='respawn',hp:a.hp,returns:f.returns};
    return;
   }
   if(f.paused){requestAnimationFrame(control);return}
   if(prior!==b.move||b.tick<lastTick){prior=b.move;used=new Set()}
   lastTick=b.tick;
   if(b.move)moves.add(b.move);
   if(b.recovering&&b.label.includes('反撃の隙'))recoveries.add(b.move);
   for(const at of warnings[b.move]||[]){
    if(b.tick>=at&&b.tick<at+6&&!used.has(at)){
     used.add(at);dodges.add(b.move+at);hold('ShiftLeft',true);hold('ShiftLeft',false);
    }
   }
   const dx=b.x-a.x,turn=Math.abs(dx)>8&&dx*a.dir<0;
   hold('KeyA',dx<-99||(turn&&dx<0));
   hold('KeyD',dx>99||(turn&&dx>0));
   hold('KeyJ',(!earned||recoveries.size===3)&&Math.abs(dx)<125&&dx*a.dir>=0);
   requestAnimationFrame(control);
  }
  requestAnimationFrame(control);
 },earned);
}

try{
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.evaluate(raw=>localStorage.setItem('maple-lua-lab.checkpoint.v1',raw),
  await fs.readFile(earned?source+'/baptist-ready.json':'work/'+prefix+'-fixture.json','utf8'));
 await page.locator('#loadProgress').click();
 await page.waitForFunction(q=>window.lab.frame.story.quests[q]?.status==='active'&&window.lab.frame.story.node==='sumeru-hub',quest);
 const route=earned?await verifySumeruBossGuide(page,arena,'sumeru-entry'):null;
 await gate(60,'sumeru-entry');
 await gate(510,arena);
 const scenery=await page.evaluate(async()=>{
  const {sceneryStatus,backgroundReady}=await import('./scenery.js');
  await backgroundReady;
  return sceneryStatus(window.lab.frame);
 });
 assert.deepEqual(scenery,{key:'baptistField',file:prefix+'-background-v1.png',state:'ready'});
 await walk(700);
 const numberSamples={};
 if(earned){
  numberSamples.bolts=await captureNumberedFieldWarning(page,{
   move:'FIB01',before:84,color:'#fff1b0',count:2,output:output+'/bolts'
  });
 }
 await page.waitForFunction(()=>{
  const b=window.lab.frame.fieldBoss;
  return b?.move==='FIB01'&&b.tick>=63&&b.tick<91;
 });
 await pause(true);
 const original=await frame(), before=original;
 assert.equal(original.fieldBoss.maxhp,1090);
 assert.deepEqual(original.fieldBoss.elementSlots,['pyro','cryo','electro']);
 assert.match(await page.locator('#fieldBossLabel').textContent(),/炎 → 氷 → 雷/);
 assert.ok(original.draws.some(d=>d.source==='baptist-field-poses-source-v1.png'));
 assert.equal(original.boss,undefined);
 await canvas.screenshot({path:output+'/'+prefix+'-png.png'});
 if(earned)packedTrials.warning=await compareFieldRectTransfer(page,'深罪の浸礼者 予告');
 await page.locator('#renderMode').selectOption('rect');
 await page.locator('#packRectArt').uncheck();
 await page.waitForFunction(()=>window.lab.frame.fieldBoss?.drawCount>100);
 const standard=await frame();
 await page.locator('#renderMode').selectOption('h32c16');
 await page.waitForFunction(n=>window.lab.frame.commands<n*.64,standard.commands);
 const light=await frame();
 assert.deepEqual([standard.t,light.t,light.fieldBoss.tick],[original.t,original.t,original.fieldBoss.tick]);
 await canvas.screenshot({path:output+'/'+prefix+'-light.png'});
 await page.locator('#renderMode').selectOption('sprite');
 await pause(false);
 await fight();
 if(earned){
  numberSamples.crystals=await captureNumberedFieldWarning(page,{
   move:'FIB02',before:108,color:'#fff1b0',output:output+'/crystals'
  });
  numberSamples.rings=await captureNumberedFieldWarning(page,{
   move:'FIB03',before:120,color:'#fff1b0',output:output+'/rings'
  });
 }
 await page.waitForFunction(()=>{
  const {fieldBoss:b,draws}=window.lab.frame;
  if(b?.move!=='FIB03'||b.tick<74||b.tick>=111||
    draws.filter(d=>d.color==='#f7edff'&&d.w===6&&d.h===5).length!==6)return false;
  window.lab.action('pause');
  return true;
 });
 await page.waitForFunction(()=>window.lab.frame.paused);
 const markings=await frame();
 assert.equal(markings.draws.filter(d=>d.color==='#f7edff'&&d.w===6&&d.h===5).length,6);
 await canvas.screenshot({path:output+'/'+prefix+'-rings.png'});
 await pause(false);
 await page.waitForFunction(()=>{
  const {fieldBoss:b,draws}=window.lab.frame;
  if(b?.move!=='FIB03'||b.tick<157||b.tick>=161||
   !draws.some(d=>d.color==='#aae8ff55'&&Math.abs(d.h-96.8)<.01))return false;
  window.lab.action('pause');
  return true;
 });
 await page.waitForFunction(()=>window.lab.frame.paused);
 await canvas.screenshot({path:output+'/'+prefix+'-burst.png'});
 if(earned)packedTrials.burst=await compareFieldRectTransfer(page,'深罪の浸礼者 三環');
 await pause(false);
 await page.waitForFunction(()=>window.baptistFieldResult,undefined,{timeout:140000});
 const play=await page.evaluate(()=>window.baptistFieldResult);
 assert.ok(play.finished,JSON.stringify(play));
 assert.deepEqual(play.moves,['FIB01','FIB02','FIB03']);
 if(earned)assert.deepEqual(play.recoveries,play.moves);
 assert.ok(play.dodgeWindows>=3);
 assert.equal(play.returns,0);
 const defeated=await frame();
 assert.deepEqual([defeated.progression.killXp-before.progression.killXp,defeated.mora-before.mora],[killXp,255]);
 assert.equal(defeated.story.quests[quest].count,1);
 await gate(65,'sumeru-entry');
 await gate(1380,'sumeru-hub');
 const beforeReport=await frame();
 await page.locator('[data-quest="'+quest+'"]').getByRole('button',{name:'報告',exact:true}).click();
 await page.waitForFunction(q=>window.lab.frame.story.quests[q].status==='complete',quest);
 const report=await frame();
 assert.deepEqual([report.progression.questXp-beforeReport.progression.questXp,report.mora-beforeReport.mora],[4600,330]);
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存しました'));
 const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
 assert.equal(saved.fieldBosses[id].hp,0);
 assert.ok(saved.fieldBosses[id].waitTicks>0);
 if(earned){
  await page.reload();
  await page.waitForFunction(()=>window.lab?.frame);
  await page.locator('#loadProgress').click();
  await page.waitForFunction(q=>window.lab.frame.story?.quests[q]?.status==='complete',quest);
  const restored=await frame();
  assert.equal(restored.story.quests[quest].cycles,1);
  assert.equal(restored.progression.level,74);
  assert.equal(restored.endgame.bosses[id].clears,1);
 }
 const panel=page.locator('#encountersPanel');
 if(await panel.getAttribute('open')===null)await panel.locator('summary').click();
 await page.getByRole('textbox',{name:'ボス名で検索'}).fill('深罪の浸礼者');
 const row=page.locator('[data-encounter="'+id+'"]');
 assert.equal(await row.getByRole('link',{name:/三環の祭場/}).getAttribute('href'),'map-art.html?node='+arena);
 assert.equal(await row.getByRole('button',{name:'模擬戦に挑戦'}).count(),0);
 await page.setViewportSize({width:390,height:844});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);
 const defaultReport=earned?'evidence/earned-sumeru-baptist-browser.json':output+'/'+prefix+'-browser.json';
 const resultPath=process.env.SUMERU_FIELD_OUTPUT?output+'/baptist-browser.json':defaultReport;
 await fs.writeFile(resultPath,JSON.stringify({
  browser:'Chrome',play,fieldKill:{xp:killXp,mora:255},commissionReport:{xp:4600,mora:330},
  persistedCooldown:true,
  ...(earned?{route,numberSamples,reloadedLevel:74,restoredCommissionCycles:1,restoredBossClears:1,packedTrials}:{}),
  sameSceneCommands:{png:original.commands,standard:standard.commands,light:light.commands},elementSlots:original.fieldBoss.elementSlots,threeMarksAndActiveRing:true,viewport390:true,errors
 },null,2)+'\n');
 console.log('Baptist field Chrome route, all moves, clear, report, save passed');
}catch(error){
 console.error(await page.evaluate(()=>({
  field:window.lab?.frame.fieldBoss,portal:window.lab?.frame.storyNearbyPortal,node:window.lab?.frame.story.node,
  play:window.baptistFieldResult,status:document.querySelector('#status')?.textContent})),errors);
 throw error;
}finally{await browser.close()}
