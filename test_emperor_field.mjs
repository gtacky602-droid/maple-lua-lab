import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {captureNumberedFieldWarning} from './tools/browser_waypoint_test.mjs';
import {compareFieldRectTransfer} from './tools/browser_rect_transfer.mjs';

const earned=process.argv.includes('--earned');
const output=process.env.LAB_FIELD_SCENE_OUTPUT||(earned?'work/earned-fontaine-emperor':'evidence');
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1200,height:910}});
const canvas=page.locator('#game'), prefix='emperor-field';
const id='boss-26160302', arena='emperor-field-cove', quest='emperor-commission';
const {killXp}=JSON.parse(await fs.readFile('evidence/emperor-field-lua.json','utf8'));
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
  const held=new Set(),moves=new Set(),dodges=new Set();
  const warnings={FEC01:[98],FEC02:[104,152],FEC03:[116]};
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
    window.emperorFieldResult={seconds:+(f.t-start).toFixed(2),moves:[...moves],dodgeWindows:dodges.size,finished:b?.phase==='respawn',hp:a.hp,returns:f.returns};
    return;
   }
   if(f.paused){requestAnimationFrame(control);return}
   if(prior!==b.move||b.tick<lastTick){prior=b.move;used=new Set()}
   lastTick=b.tick;
   if(b.move)moves.add(b.move);
   for(const at of warnings[b.move]||[]){
    if(b.tick>=at&&b.tick<at+6&&!used.has(at)){
     used.add(at);dodges.add(b.move+at);hold('ShiftLeft',true);hold('ShiftLeft',false);
    }
   }
   const dx=b.x-a.x,turn=Math.abs(dx)>8&&dx*a.dir<0;
   hold('KeyA',dx<-99||(turn&&dx<0));
   hold('KeyD',dx>99||(turn&&dx>0));
   hold('KeyJ',(!earned||window.emperorCounterReady)&&Math.abs(dx)<125&&dx*a.dir>=0);
   requestAnimationFrame(control);
  }
  requestAnimationFrame(control);
 },earned);
}

async function mapRoute(){
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.press('KeyM');
 const atlas=page.locator('#worldAtlas');
 await atlas.waitFor();
 await page.locator('#atlasRegion').selectOption('region-05');
 await page.waitForFunction(()=>window.lab.frame.worldMap?.region==='region-05');
 await page.locator('#atlasLayer').selectOption('boss');
 await page.locator('#atlasField').selectOption(arena);
 await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,arena);
 const route=(await frame()).worldMap.guide;
 assert.equal(route.status,'ready');
 const stops=route.stops.map(stop=>[stop.id,stop.mode]);
 assert.deepEqual(stops,[['fontaine-field','walk'],[arena,'walk']]);
 await page.locator('#atlasClose').click();
 await atlas.waitFor({state:'hidden'});
 return stops;
}

try{
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.evaluate(raw=>localStorage.setItem('maple-lua-lab.checkpoint.v1',raw),
  await fs.readFile(earned?output+'/emperor-ready.json':'work/'+prefix+'-fixture.json','utf8'));
 await page.locator('#loadProgress').click();
 await page.waitForFunction(q=>window.lab.frame.story.quests[q]?.status==='active'&&window.lab.frame.story.node==='fontaine-hub',quest);
 const route=earned?await mapRoute():null;
 await gate(1380,'fontaine-field');
 await gate(510,arena);
 const scenery=await page.evaluate(async()=>{
  const {sceneryStatus,backgroundReady}=await import('./scenery.js');
  await backgroundReady;
  return sceneryStatus(window.lab.frame);
 });
 assert.deepEqual(scenery,{key:'emperorField',file:prefix+'-background-v1.png',state:'ready'});
 await walk(700);
 await page.waitForFunction(()=>{
  const b=window.lab.frame.fieldBoss;
  return b?.move==='FEC01'&&b.tick>=63&&b.tick<91;
 });
 await pause(true);
 const original=await frame(), before=original;
 assert.equal(original.fieldBoss.maxhp,980);
 assert.equal(original.fieldBoss.form,'guarded');
 assert.ok(original.draws.some(d=>d.source==='emperor-field-poses-source-v1.png'));
 assert.equal(original.boss,undefined);
 await canvas.screenshot({path:output+'/'+prefix+'-png.png'});
 await page.locator('#renderMode').selectOption('rect');
 await page.locator('#packRectArt').uncheck();
 await page.waitForFunction(()=>!window.lab.frame.rectBatches
  &&!window.lab.frame.draws.some(d=>d.source==='emperor-field-poses-source-v1.png'));
 const standard=await frame();
 await page.locator('#renderMode').selectOption('h32c16');
 await page.waitForFunction(n=>window.lab.frame.commands<n*.64,standard.commands);
 const light=await frame();
 assert.deepEqual([standard.t,light.t,light.fieldBoss.tick],[original.t,original.t,original.fieldBoss.tick]);
 await canvas.screenshot({path:output+'/'+prefix+'-light.png'});
 const packed=earned?{claw:await compareFieldRectTransfer(page,'鉄甲熔炎帝王 白鋏の予告')}:null;
 await page.locator('#packRectArt').evaluate(input=>{if(input.checked)input.click()});
 await page.locator('#renderMode').selectOption('sprite');
 await pause(false);
 await fight();
 const fireOrder=earned?await captureNumberedFieldWarning(page,{
  move:'FEC02',before:108,color:'#fff1b0',count:2,output:output+'/emperor-fire-order'
 }):null;
 await page.waitForFunction(()=>{
  const {fieldBoss:b,draws}=window.lab.frame;
  if(b?.move!=='FEC02'||b.tick<95||b.tick>=107||
    !draws.some(d=>d.color==='#ffad66'&&d.w===12&&d.h===8))return false;
  window.lab.action('pause');
  return true;
 });
 await page.waitForFunction(()=>window.lab.frame.paused);
 await canvas.screenshot({path:output+'/'+prefix+'-fire.png'});
 await pause(false);
 await page.waitForFunction(()=>{
  const {fieldBoss:b,draws}=window.lab.frame;
  if(b?.move!=='FEC03'||b.form!=='exposed'||b.tick<180||b.tick>=260||
   !draws.some(d=>d.source==='emperor-field-poses-source-v1.png'&&d.h===91))return false;
  window.lab.action('pause');
  return true;
 });
 await page.waitForFunction(()=>window.lab.frame.paused);
 assert.match(await page.locator('#fieldBossLabel').textContent(),/正面から反撃/);
 const exposed=await frame();
 assert.equal(exposed.fieldBoss.exposureTicks,312-exposed.fieldBoss.tick);
 assert.match(await page.locator('#fieldBossLabel').textContent(),/あと\d+\.\d秒/);
 await canvas.screenshot({path:output+'/'+prefix+'-exposed.png'});
 if(earned){
  await page.locator('#renderMode').selectOption('h32c16');
  await page.waitForFunction(()=>window.lab.frame.commands>1000);
  const compressed=await frame();
  assert.equal(compressed.fieldBoss.exposureTicks,exposed.fieldBoss.exposureTicks);
  const timer=f=>f.draws.find(d=>d.color==='#a6eee7'&&d.h===3);
  assert.ok(timer(exposed));
  assert.deepEqual(timer(compressed),timer(exposed));
  await canvas.screenshot({path:output+'/'+prefix+'-exposed-light.png'});
  packed.exposed=await compareFieldRectTransfer(page,'鉄甲熔炎帝王 双角の反撃時間');
  await page.locator('#renderMode').selectOption('sprite');
  await page.evaluate(()=>{window.emperorCounterReady=true});
 }
 await pause(false);
 await page.waitForFunction(()=>window.emperorFieldResult,undefined,{timeout:140000});
 const play=await page.evaluate(()=>window.emperorFieldResult);
 assert.ok(play.finished,JSON.stringify(play));
 assert.deepEqual(play.moves,['FEC01','FEC02','FEC03']);
 assert.ok(play.dodgeWindows>=3);
 assert.equal(play.returns,0);
 const defeated=await frame();
 assert.deepEqual([defeated.progression.killXp-before.progression.killXp,defeated.mora-before.mora],[killXp,280]);
 assert.equal(defeated.story.quests[quest].count,1);
 await gate(65,'fontaine-field');
 await gate(60,'fontaine-hub');
 const beforeReport=await frame();
 await page.locator('[data-quest="'+quest+'"]').getByRole('button',{name:'報告',exact:true}).click();
 await page.waitForFunction(q=>window.lab.frame.story.quests[q].status==='complete',quest);
 const report=await frame();
 assert.deepEqual([report.progression.questXp-beforeReport.progression.questXp,report.mora-beforeReport.mora],[5000,360]);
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
  const recovered=await frame();
  assert.equal(recovered.story.quests[quest].cycles,1);
  assert.equal(recovered.endgame.bosses[id].clears,1);
  assert.equal(recovered.story.quests['fontaine-understage-crew'].status,'complete');
 }
 const panel=page.locator('#encountersPanel');
 if(await panel.getAttribute('open')===null)await panel.locator('summary').click();
 await page.getByRole('textbox',{name:'ボス名で検索'}).fill('鉄甲熔炎帝王');
 const row=page.locator('[data-encounter="'+id+'"]');
 assert.equal(await row.getByRole('link',{name:/熔殻の洞/}).getAttribute('href'),'map-art.html?node='+arena);
 assert.equal(await row.getByRole('button',{name:'模擬戦に挑戦'}).count(),0);
 await page.setViewportSize({width:390,height:844});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);
 const reportPath=process.env.LAB_FIELD_SCENE_REPORT||
  (earned?'evidence/earned-fontaine-emperor-browser.json':output+'/'+prefix+'-browser.json');
 await fs.writeFile(reportPath,JSON.stringify({
  browser:'Chrome',play,fieldKill:{xp:killXp,mora:280},commissionReport:{xp:5000,mora:360},
  persistedCooldown:true,
  sameSceneCommands:{png:original.commands,standard:standard.commands,light:light.commands},guardedAndExposed:true,fallArcVisible:true,viewport390:true,errors,
  ...(earned?{route,fireOrder,packed,exposedRemainingTicks:exposed.fieldBoss.exposureTicks,restoredCommission:true}:{})
 },null,2)+'\n');
 console.log('Emperor field Chrome route, all moves, clear, report, save passed');
}catch(error){
 console.error(await page.evaluate(()=>({
  field:window.lab?.frame.fieldBoss,portal:window.lab?.frame.storyNearbyPortal,node:window.lab?.frame.story.node,
  play:window.emperorFieldResult,status:document.querySelector('#status')?.textContent})),errors);
 throw error;
}finally{await browser.close()}
