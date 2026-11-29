import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {compareFieldRectTransfer} from './tools/browser_rect_transfer.mjs';
import {verifySumeruBossGuide} from './tools/browser_waypoint_test.mjs';

const earned=process.argv.includes('--earned');
const output=process.env.LAB_OUTPUT_DIR??(earned?'work/earned-sumeru-dendro-matrix':'evidence');
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1200,height:910}});
const canvas=page.locator('#game'), prefix='asimon-field';
const id='boss-24050101', arena='asimon-field-ruins', quest='asimon-commission';
const {killXp}=JSON.parse(await fs.readFile('evidence/asimon-field-lua.json','utf8'));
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
 await page.evaluate(earnedRun=>{
  const held=new Set(),moves=new Set(),dodges=new Set();
  const warnings={FMT01:[92,152],FMT02:[104,146,188],FMT03:[140]};
  let prior='',lastTick=-1,used=new Set(),pastCloak=false,normalHitDuringCloak=false,priorHp,priorCooldown=0;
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
    window.asimonFieldResult={seconds:+(f.t-start).toFixed(2),moves:[...moves],dodgeWindows:dodges.size,normalHitDuringCloak,finished:b?.phase==='respawn',hp:a.hp,returns:f.returns};
    return;
   }
   if(f.paused){requestAnimationFrame(control);return}
   if(prior!==b.move||b.tick<lastTick){prior=b.move;used=new Set()}
   lastTick=b.tick;
   if(b.move)moves.add(b.move);
   if(b.move==='FMT03'&&b.tick>=180)pastCloak=true;
   const cooldown=a.cd?.normal??0;
   if(b.cloaked&&b.hp<priorHp&&cooldown>priorCooldown)normalHitDuringCloak=true;
   priorHp=b.hp;priorCooldown=cooldown;
   for(const at of warnings[b.move]||[]){
    if(b.tick>=at&&b.tick<at+6&&!used.has(at)){
     used.add(at);dodges.add(b.move+at);hold('ShiftLeft',true);hold('ShiftLeft',false);
    }
   }
   const dx=b.x-a.x,turn=Math.abs(dx)>8&&dx*a.dir<0;
   hold('KeyA',dx<-99||(turn&&dx<0));
   hold('KeyD',dx>99||(turn&&dx>0));
   hold('KeyJ',(!earnedRun||pastCloak&&(b.cloaked||normalHitDuringCloak))&&Math.abs(dx)<125&&dx*a.dir>=0);
   requestAnimationFrame(control);
  }
  requestAnimationFrame(control);
 },earned);
}

try{
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.evaluate(raw=>localStorage.setItem('maple-lua-lab.checkpoint.v1',raw),
  await fs.readFile(earned?output+'/asimon-ready.json':'work/'+prefix+'-fixture.json','utf8'));
 await page.locator('#loadProgress').click();
 await page.waitForFunction(q=>window.lab.frame.story.quests[q]?.status==='active'&&window.lab.frame.story.node==='sumeru-hub',quest);
 let route;
 if(earned){
  const current=await frame();
  assert.equal(current.progression.level,70);
  assert.equal(current.story.quests['sum-collei-guide'].status,'complete');
  route=await verifySumeruBossGuide(page,arena,'sumeru-entry');
 }
 await gate(60,'sumeru-entry');
 await gate(1210,arena);
 const scenery=await page.evaluate(async()=>{
  const {sceneryStatus,backgroundReady}=await import('./scenery.js');
  await backgroundReady;
  return sceneryStatus(window.lab.frame);
 });
 assert.deepEqual(scenery,{key:'asimonField',file:prefix+'-background-v1.png',state:'ready'});
 await walk(700);
 await page.waitForFunction(()=>{
  const b=window.lab.frame.fieldBoss;
  return b?.move==='FMT01'&&b.tick>=63&&b.tick<91;
 });
 await pause(true);
 const original=await frame(), before=original;
 assert.equal(original.fieldBoss.maxhp,1100);
 assert.ok(original.draws.some(d=>d.source==='asimon-field-poses-source-v1.png'));
 assert.equal(original.boss,undefined);
 await canvas.screenshot({path:output+'/'+prefix+'-png.png'});
 await page.locator('#renderMode').selectOption('rect');
 await page.locator('#packRectArt').uncheck();
 await page.waitForFunction(()=>!window.lab.frame.draws.some(d=>d.source==='asimon-field-poses-source-v1.png'||d.kind==='rect_runs'));
 const standard=await frame();
 await page.locator('#renderMode').selectOption('h32c16');
 await page.waitForFunction(n=>window.lab.frame.commands<n*.64,standard.commands);
 const light=await frame();
 assert.deepEqual([standard.t,light.t,light.fieldBoss.tick],[original.t,original.t,original.fieldBoss.tick]);
 await canvas.screenshot({path:output+'/'+prefix+'-light.png'});
 await page.locator('#renderMode').selectOption('sprite');
 await pause(false);
 await fight();
 await page.waitForFunction(()=>{
  const {fieldBoss:b,draws}=window.lab.frame;
  if(b?.move!=='FMT02'||b.tick<109||b.tick>=113||
   !draws.some(d=>d.color==='#fff5d2'&&Math.abs(d.h-114.4)<.01))return false;
  window.lab.action('pause');
  return true;
 });
 await page.waitForFunction(()=>window.lab.frame.paused);
 await canvas.screenshot({path:output+'/'+prefix+'-pillar.png'});
 const pillarTransfer=earned?await compareFieldRectTransfer(page,'半永久統制マトリックス 三点の光柱'):undefined;
 await pause(false);
 await page.waitForFunction(()=>{
  const {fieldBoss:b,draws}=window.lab.frame;
  if(b?.move!=='FMT03'||b.tick<88||b.tick>=101||!draws.some(d=>d.opacity===.45))return false;
  window.lab.action('pause');
  return true;
 });
 await page.waitForFunction(()=>window.lab.frame.paused);
 const faded=await frame();
 assert.ok(faded.draws.some(d=>d.source===prefix+'-poses-source-v1.png'&&d.opacity===.45));
 assert.match(await page.locator('#fieldBossLabel').innerText(),/透影移動・核に攻撃可能/);
 const fadeScreenshot=await canvas.screenshot({path:output+'/'+prefix+'-faded.png'});
 let cloakCommands,cloakTransfer;
 if(earned){
  cloakTransfer=await compareFieldRectTransfer(page,'半永久統制マトリックス 透影移動');
  await page.waitForFunction(()=>window.lab.frame.draws.some(d=>d.kind==='boss_sprite'&&d.opacity===.45));
  await page.locator('#renderMode').selectOption('rect');
  await page.waitForFunction(()=>!window.lab.frame.draws.some(d=>d.kind==='boss_sprite'));
  const standard=await frame();
  await page.locator('#renderMode').selectOption('h32c16');
  await page.waitForFunction(n=>window.lab.frame.commands<n*.72,standard.commands);
  const light=await frame();
  assert.deepEqual([standard.t,light.t,light.fieldBoss.destination],[faded.t,faded.t,faded.fieldBoss.destination]);
  assert.ok(light.draws.some(d=>d.kind==='rect'&&d.opacity===.45));
  await canvas.screenshot({path:output+'/asimon-cloak-light.png'});
  cloakCommands={png:faded.commands,standard:standard.commands,light:light.commands};
  await page.locator('#renderMode').selectOption('sprite');
  await page.waitForFunction(()=>window.lab.frame.draws.some(d=>d.kind==='boss_sprite'&&d.opacity===.45));
 }
 const cdp=await page.context().newCDPSession(page);
 await cdp.send('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-transparency',value:'reduce'}]});
 assert.equal(await page.evaluate(()=>matchMedia('(prefers-reduced-transparency: reduce)').matches),true);
 const setting=await page.evaluate(async()=>{
  const {combatOpacity}=await import('./sprite-images.js');
  return combatOpacity({opacity:.45});
 });
 assert.equal(setting,1);
 await page.locator('#renderMode').selectOption('h32c16');
 await page.waitForFunction(()=>window.lab.frame.draws.some(d=>d.kind==='rect'&&d.opacity===.45));
 await page.locator('#renderMode').selectOption('sprite');
 await page.waitForFunction(()=>window.lab.frame.draws.some(d=>d.kind==='boss_sprite'&&d.opacity===.45));
 const opaque=await frame();
 const opaqueScreenshot=await canvas.screenshot({path:output+'/'+prefix+'-reduced-transparency.png'});
 assert.ok(!fadeScreenshot.equals(opaqueScreenshot));
 assert.equal(faded.t,opaque.t);
 const sameStateOpacity={normal:.45,reduced:1,tick:faded.fieldBoss.tick};
 await cdp.send('Emulation.setEmulatedMedia',{features:[]});
 await pause(false);
 await page.waitForFunction(()=>window.asimonFieldResult,undefined,{timeout:140000});
 const play=await page.evaluate(()=>window.asimonFieldResult);
 assert.ok(play.finished,JSON.stringify(play));
 assert.deepEqual([...play.moves].sort(),['FMT01','FMT02','FMT03']);
 assert.ok(play.dodgeWindows>=3);
 assert.equal(play.returns,0);
 if(earned)assert.ok(play.normalHitDuringCloak);
 const defeated=await frame();
 assert.deepEqual([defeated.progression.killXp-before.progression.killXp,defeated.mora-before.mora],[killXp,245]);
 assert.equal(defeated.story.quests[quest].count,1);
 await gate(65,'sumeru-entry');
 await gate(1380,'sumeru-hub');
 const beforeReport=await frame();
 await page.locator('[data-quest="'+quest+'"]').getByRole('button',{name:'報告',exact:true}).click();
 await page.waitForFunction(q=>window.lab.frame.story.quests[q].status==='complete',quest);
 const report=await frame();
 assert.deepEqual([report.progression.questXp-beforeReport.progression.questXp,report.mora-beforeReport.mora],[4200,310]);
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存しました'));
 const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
 assert.equal(saved.fieldBosses[id].hp,0);
 assert.ok(saved.fieldBosses[id].waitTicks>0);
 if(earned){
  await page.reload();
  await page.waitForFunction(()=>window.lab?.frame);
  await page.locator('#loadProgress').click();
  await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('町から再開'));
  const current=await frame();
  assert.equal(current.story.node,'sumeru-hub');
  assert.equal(current.story.quests[quest].status,'complete');
  assert.equal(current.story.quests[quest].cycles,1);
  assert.equal(current.endgame.bosses[id].clears,1);
 }
 const panel=page.locator('#encountersPanel');
 if(await panel.getAttribute('open')===null)await panel.locator('summary').click();
 await page.getByRole('textbox',{name:'ボス名で検索'}).fill('半永久統制マトリックス');
 const row=page.locator('[data-encounter="'+id+'"]');
 assert.equal(await row.getByRole('link',{name:/砂鏡の遺構/}).getAttribute('href'),'map-art.html?node='+arena);
 assert.equal(await row.getByRole('button',{name:'模擬戦に挑戦'}).count(),0);
 await page.setViewportSize({width:390,height:844});
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);
 await fs.writeFile(process.env.LAB_EVIDENCE_FILE??(earned?'evidence/earned-sumeru-asimon-browser.json':'evidence/'+prefix+'-browser.json'),JSON.stringify({
  browser:'Chrome',play,...(earned?{levelAtEntry:70,route,cloakCommands,pillarTransfer,cloakTransfer,commissionRestored:true}:{}),fieldKill:{xp:killXp,mora:245},commissionReport:{xp:4200,mora:310},
  persistedCooldown:true,
  sameSceneCommands:{png:original.commands,standard:standard.commands,light:light.commands},sameStateOpacity,fullPillarHeight:true,viewport390:true,errors
 },null,2)+'\n');
 console.log('Matrix field Chrome route, all moves, clear, report, save passed');
}catch(error){
 console.error(await page.evaluate(()=>({
  field:window.lab?.frame.fieldBoss,portal:window.lab?.frame.storyNearbyPortal,node:window.lab?.frame.story.node,
  play:window.asimonFieldResult,status:document.querySelector('#status')?.textContent})),errors);
 throw error;
}finally{await browser.close()}
