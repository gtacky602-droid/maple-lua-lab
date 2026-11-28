import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {captureRectTransfer} from './tools/browser_rect_transfer.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const source=process.env.IMMORTAL_CONSTRUCT_EARNED_SAVE??'work/earned-drifting-snow/complete.json';
const out=process.env.IMMORTAL_CONSTRUCT_OUTPUT??'work/earned-immortal';
const url=process.env.LAB_URL??'http://127.0.0.1:51381/';
const bytes=await fs.readFile(source),input=JSON.parse(bytes);
const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const [hub,road,arena]=['snezhnaya-hub','snezhnaya-field','immortal-construct-root-hollow'];
const boss='boss-25140101',quest='immortal-construct-commission',sprite='immortal-construct-field-poses-source-v1.png';
const equipment=save=>save.inventory.items.filter(item=>item.owner>0).sort((a,b)=>a.id-b.id);
const feather=equipment(input).find(item=>item.owner===1&&item.slot===2), weapon=input.weapons.equipped.traveler;
const reports=save=>Object.values(save.story.quests).filter(q=>q.status==='complete').length;
assert.ok(feather&&weapon&&!input.endgame.bosses[boss]&&!input.story.quests[quest]);
await fs.mkdir(out,{recursive:true});

const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1200,height:940}});
page.setDefaultTimeout(40000);
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
const drive=waypointDriver(page,Object.fromEntries(graph.nodes.map(node=>[node.id,node])));
const canvas=page.locator('#game'),quality=page.locator('#renderMode'),pack=page.locator('#packRectArt');
const read=()=>page.evaluate(()=>{
 const {fieldBoss,actors,active,t,story,progression,mora,returns}=window.lab.frame;
 return {boss:fieldBoss,actor:actors[active-1],active,t,node:story.node,progression,mora,returns};
});
const stored=view=>view.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));

async function importSave(view,file){
 await view.goto(url);
 await view.waitForFunction(()=>window.lab?.frame);
 await view.locator('#importSave').setInputFiles(file);
 await view.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
}

async function saveProgress(){
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存しました'));
 return stored(page);
}

async function gear(actions,weapon){
 const oldAtk=(await read()).actor.atk;
 await page.evaluate(actions=>actions.forEach(action=>window.lab.action(action)),actions);
 await page.waitForFunction(([id,oldAtk])=>window.lab.frame.weaponView?.traveler===id && window.lab.frame.actors[0].atk!==oldAtk,[weapon,oldAtk]);
 return (await read()).actor.atk;
}

async function enter(){
 if(!await page.evaluate(()=>window.lab.frame.holdAllyFire))await page.locator('#allyFire').click();
 await page.waitForFunction(()=>window.lab.frame.holdAllyFire);
 for(const id of [road,arena])await drive.cross(id);
}

async function at(move,first,last=510){
 await page.waitForFunction(([move,first])=>{
  const b=window.lab.frame.fieldBoss;
  return b?.move===move&&b.tick>=first;
 },[move,first]);
 const state=await read();
 assert.ok(state.boss.tick<last,move+' reached tick '+state.boss.tick);
 return state;
}

async function face(x){
 const {actor}=await read();
 const dir=Math.sign(x-actor.x);
 if(dir===actor.dir||!dir)return;
 const key=dir<0?'KeyA':'KeyD';
 await page.keyboard.down(key);
 try{await page.waitForFunction(dir=>window.lab.frame.actors[window.lab.frame.active-1].dir===dir,dir)}
 finally{await page.keyboard.up(key)}
}

async function pause(value){
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.press('KeyP');
 await page.waitForFunction(value=>window.lab.frame.paused===value,value);
}

async function capture(name,from,to){
 await pause(true);
 const {t,boss:phase}=await read();
 assert.equal(phase.move,'IC03');
 assert.ok(phase.tick>=from&&phase.tick<to,name+' at '+phase.tick);
 await canvas.screenshot({path:path.join(out,name+'-png.png')});
 const profiles={};
 for(const profile of ['h48c32','h32c16']){
  const raw=await captureRectTransfer(page,profile,false,async()=>{
   await quality.selectOption(profile);
   await pack.uncheck();
  });
  const packed=await captureRectTransfer(page,profile,true,()=>pack.check());
  assert.equal(packed.raster,raw.raster,name+' '+profile);
  assert.equal(raw.snapshot.t,t);
  assert.equal(packed.snapshot.t,t);
  assert.ok(packed.snapshot.fieldBoss.drawCount<raw.snapshot.fieldBoss.drawCount&&packed.gzipBytes<raw.gzipBytes);
  profiles[profile]={plainDraws:raw.snapshot.fieldBoss.drawCount,packedDraws:packed.snapshot.fieldBoss.drawCount,
   plainGzip:raw.gzipBytes,packedGzip:packed.gzipBytes,identicalPixels:true};
  await canvas.screenshot({path:path.join(out,name+'-'+profile+'.png')});
 }
 await quality.selectOption('sprite');
 await page.waitForFunction(src=>window.lab.frame.draws.some(d=>d.source===src),sprite);
 await pause(false);
 return {label:phase.label,tick:phase.tick,form:phase.form,profiles};
}

async function beginBloom(){
 await enter();
 await drive.walk(855);
 const initial=await read();
 assert.deepEqual([initial.progression.level,initial.boss.maxhp,initial.boss.draftMoves],[200,1260,undefined]);
 const glow=await at('IC03',61,118);
 assert.equal(glow.boss.hp,initial.boss.hp);
 assert.equal(glow.boss.form,'life');
 return glow;
}

async function selectActor(id){
 if((await read()).active===id)return;
 await page.keyboard.press('KeyE');
 await page.waitForFunction(id=>window.lab.frame.active===id,id);
}

async function attackUntil(predicate,timeout){
 await page.keyboard.down('KeyJ');
 try{await page.waitForFunction(predicate,null,{timeout})}
 finally{await page.keyboard.up('KeyJ')}
}

try{
 await importSave(page,source);
 await drive.waitNode(hub);
 const originalAttack=(await read()).actor.atk;
 const trialAttack=await gear(['artifact_remove:'+feather.id],weapon);
 assert.ok(trialAttack>0&&trialAttack<originalAttack/4);
 await drive.accept(quest);
 const readyFile=path.join(out,'ready.json');
 await fs.writeFile(readyFile,JSON.stringify(await saveProgress(),null,2)+'\n');

 const initial=await beginBloom();
 await selectActor(2);
 const companion=await read();
 assert.ok(companion.actor.atk<trialAttack/2&&companion.actor.hp>0);
 await face(initial.boss.x);
 await at('IC03',120,140);
 await page.locator('#fieldBossLabel').filter({hasText:'灼焔の華・本体にあと3打'}).waitFor();
 await attackUntil(()=>window.lab.frame.fieldBoss?.immortalConstruct?.hitsLeft===2,800);
 await pause(true);
 const during=await read();
 const midFile=path.join(out,'during-bloom.json');
 const mid=await saveProgress();
 assert.equal(mid.fieldBosses[boss].hp,during.boss.hp);
 assert.ok(during.boss.hp<initial.boss.hp&&during.boss.immortalConstruct.hitsLeft===2);
 assert.equal(mid.fieldBosses[boss].flags,undefined);
 await fs.writeFile(midFile,JSON.stringify(mid,null,2)+'\n');
 await page.evaluate(()=>{
  window.bloomHitsLeft=[3,2];
  const collect=()=>{
   const n=window.lab.frame.fieldBoss?.immortalConstruct?.hitsLeft;
   if(n===undefined)return;
   if(window.bloomHitsLeft.at(-1)!==n)window.bloomHitsLeft.push(n);
   requestAnimationFrame(collect);
  };
  requestAnimationFrame(collect);
 });
 await pause(false);
 await attackUntil(()=>window.lab.frame.fieldBoss?.immortalConstruct?.interrupted,2900);
 const down=await read();
 const hitsLeft=await page.evaluate(()=>window.bloomHitsLeft);
 assert.deepEqual(hitsLeft,[3,2,1]);
 assert.equal(down.boss.form,'recover');
 assert.ok(down.boss.recoveryTicks>0&&down.boss.hp>0&&down.boss.hp<during.boss.hp&&down.boss.tick<300);
 assert.deepEqual([down.mora,down.progression.killXp],[initial.mora,initial.progression.killXp]);
 await canvas.screenshot({path:path.join(out,'interrupted-png.png')});

 await importSave(page,readyFile);
 await drive.waitNode(hub);
 await selectActor(1);
 const natural=await beginBloom();
 const scenery=await page.evaluate(async()=>{
  const {loadScenery,sceneryStatus}=await import('./scenery.js');
  await loadScenery(window.lab.frame);
  return sceneryStatus(window.lab.frame);
 });
 assert.deepEqual(scenery,{key:'immortalConstructField',file:'immortal-construct-field-background-v1.png',state:'ready'});
 const side=Math.sign(natural.actor.x-natural.boss.x);
 assert.equal(side,-1);
 await drive.walk(natural.boss.x-side*71);
 const outside=await read();
 assert.ok(outside.actor.x>natural.boss.x+30&&outside.boss.tick<120);
 await at('IC03',121,143);
 const opening=await capture('opening',120,144);
 const phases=[];
 for(const [from,to,name] of [[146,158,'first'],[230,242,'second'],[326,342,'bloom']]){
  await at('IC03',from,to);
  phases.push(await capture(name,from,to));
 }
 const recovery=await at('IC03',361,405);
 assert.equal(recovery.actor.hp,outside.actor.hp);
 assert.equal(recovery.boss.hp,natural.boss.hp);
 assert.ok(recovery.boss.recoveryTicks>0&&!recovery.boss.immortalConstruct.interrupted);
 await canvas.screenshot({path:path.join(out,'natural-recovery-png.png')});

 await importSave(page,midFile);
 await drive.waitNode(hub);
 await selectActor(1);
 await enter();
 await drive.walk(510);
 const restored=await read();
 assert.equal(restored.boss.hp,mid.fieldBosses[boss].hp);
 assert.equal(restored.boss.form,'idle');
 assert.equal(restored.boss.immortalConstruct.hitsLeft,undefined);
 await drive.walk(855);
 const basics=await at('IC01',4,104);
 assert.equal(basics.boss.hp,restored.boss.hp);
 await at('IC02',4,128);
 const freshBloom=await at('IC03',120,143);
 assert.equal(freshBloom.boss.immortalConstruct.hitsLeft,3);
 assert.equal(freshBloom.boss.hp,restored.boss.hp);
 await page.evaluate(()=>{
  document.activeElement.blur();
  const held=new Set();
  function hold(code,on){
   if(on===held.has(code))return;
   if(on)held.add(code);
   else held.delete(code);
   window.dispatchEvent(new KeyboardEvent(on?'keydown':'keyup',{code,bubbles:true}));
  }
  function approachAndAttack(){
   const f=window.lab.frame,a=f.actors[f.active-1],b=f.fieldBoss;
   if(!b||b.phase==='respawn'||a.hp<=0){
    for(const code of held)hold(code,false);
    return;
   }
   const dx=b.x-a.x;
   hold('KeyA',dx<56);
   hold('KeyD',dx>92||dx>=56&&a.dir<0);
   hold('KeyJ',dx>=18&&dx<128&&a.dir>0);
   requestAnimationFrame(approachAndAttack);
  }
  requestAnimationFrame(approachAndAttack);
 });
 await page.waitForFunction(()=>window.lab.frame.fieldBoss?.phase==='respawn',null,{timeout:18000});
 const defeated=await read();
 assert.equal(defeated.returns,0);
 const reward={xp:defeated.progression.killXp-restored.progression.killXp,mora:defeated.mora-restored.mora};
 // The Lv200 save receives 3% of the Lv142 boss EXP.
 assert.deepEqual(reward,{xp:38960,mora:550});
 await drive.count(quest,1);
 for(const id of [road,hub])await drive.cross(id);
 assert.equal(await gear(['artifact_equip:'+feather.id],weapon),originalAttack);
 const pre=await read();
 await drive.report(quest);
 const post=await read();
 assert.deepEqual([post.progression.questXp-pre.progression.questXp,post.mora-pre.mora],[10600,720]);
 const saved=await saveProgress();
 assert.deepEqual(saved.weapons,input.weapons);
 assert.deepEqual(saved.loadout,input.loadout);
 assert.deepEqual(equipment(saved),equipment(input));
 const checkpoint=path.join(out,'complete.json');
 await fs.writeFile(checkpoint,JSON.stringify(saved,null,2)+'\n');
 const fresh=await browser.newPage();
 fresh.on('pageerror',error=>errors.push(error.message));
 await importSave(fresh,checkpoint);
 const final=await stored(fresh);
 assert.equal(final.endgame.bosses[boss].clears,1);
 assert.deepEqual(final.endgame.bosses['boss-25135202'],input.endgame.bosses['boss-25135202']);
 assert.deepEqual(final.endgame.weekly,input.endgame.weekly);
 assert.equal(final.story.quests[quest].status,'complete');
 assert.equal(reports(final),reports(input)+1);
 assert.deepEqual(errors,[]);
 const result={inputSha256:createHash('sha256').update(bytes).digest('hex'),level:defeated.progression.level,
  journeys:drive.journeys,gear:{trialAttack,companionAttack:companion.actor.atk,originalAttack},scenery,
  interruption:{tick:down.boss.tick,hitsLeft,parentHpBefore:initial.boss.hp,parentHpAfter:down.boss.hp,noIndividualRewards:true},
  natural:{heroDamage:outside.actor.hp-recovery.actor.hp,bossHp:natural.boss.hp,finalHp:recovery.boss.hp},
  restoredBloom:{savedDuringCounter:true,savedHitsLeft:during.boss.immortalConstruct.hitsLeft,hp:restored.boss.hp,
   restartedAt:freshBloom.boss.immortalConstruct.hitsLeft,moves:['IC01','IC02','IC03']},
  captures:{opening,first:phases[0],second:phases[1],bloom:phases[2]},
  reward,reportReward:{xp:10600,mora:720},fieldClears:1,reported:reports(final),
  priorWeeklyRecordsPreserved:true,returns:defeated.returns,errors};
 await fs.writeFile(path.join(out,'browser.json'),JSON.stringify(result,null,2)+'\n');
 console.log('Verified Immortal Construct clear, quest report '+result.reported+' and eight pixel-identical transfers.');
}catch(error){
 const state=await read().catch(()=>null);
 const status=await page.locator('#status').textContent().catch(()=>null);
 console.error({node:state?.node,boss:state?.boss,x:state?.actor.x,y:state?.actor.y,hp:state?.actor.hp,status,errors});
 throw error;
}finally{await browser.close()}
