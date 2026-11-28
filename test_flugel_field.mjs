import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {captureRectTransfer} from './tools/browser_rect_transfer.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const source=process.env.FLUGEL_EARNED_SAVE??'work/earned-vigil/complete.json';
const out=process.env.FLUGEL_OUTPUT??'work/earned-flugel';
const url=process.env.LAB_URL??'http://127.0.0.1:51377/';
const bytes=await fs.readFile(source),input=JSON.parse(bytes);
const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const [hub,road,arena]=['snezhnaya-hub','snezhnaya-field','flugel-tundra-basin'];
const boss='boss-26310501',quest='flugel-commission',sprite='flugel-field-poses-source-v1.png';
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
 const {fieldBoss,actors:[actor],radiantCocoons,t,story,progression,mora,returns}=window.lab.frame;
 return {boss:fieldBoss,actor,mark:radiantCocoons?.find(m=>m.actor===1),t,node:story.node,progression,mora,returns};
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

async function at(move,first,last=528){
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
 try{await page.waitForFunction(dir=>window.lab.frame.actors[0].dir===dir,dir)}
 finally{await page.keyboard.up(key)}
}

async function pause(value){
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.press('KeyP');
 await page.waitForFunction(value=>window.lab.frame.paused===value,value);
}

async function capture(name,move,check){
 await pause(true);
 const {t,boss:phase}=await read();
 assert.equal(phase.move,move);
 check(phase,await page.evaluate(()=>window.lab.frame.draws.filter(d=>d.kind==='text').map(d=>d.text)));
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

async function strike(previousHp,form,finish=false){
 await page.keyboard.down('KeyJ');
 try{
  await page.waitForFunction(hp=>window.lab.frame.fieldBoss?.hp<hp,previousHp,{timeout:2400});
  const hit=await read();
  if(!finish||hit.boss.phase!=='respawn')assert.equal(hit.boss.form,form);
  if(finish)await page.waitForFunction(()=>window.lab.frame.fieldBoss?.phase==='respawn',null,{timeout:9000});
  return hit;
 }finally{await page.keyboard.up('KeyJ')}
}

try{
 await importSave(page,source);
 await drive.waitNode('dornman-camp');
 await drive.warp(hub);
 const originalAttack=(await read()).actor.atk;
 const trialAttack=await gear(['artifact_remove:'+feather.id,'weapon_equip:traveler:SW04'],'SW04');
 assert.ok(trialAttack>0&&trialAttack<originalAttack/4);
 await drive.accept(quest);
 await enter();
 await drive.walk(855);
 const initial=await read();
 assert.deepEqual([initial.progression.level,initial.boss.maxhp,initial.boss.draftMoves],[200,1180,undefined]);
 assert.equal(initial.boss.flugel.ward,undefined);
 const scenery=await page.evaluate(async()=>{
  const {loadScenery,sceneryStatus}=await import('./scenery.js');
  await loadScenery(window.lab.frame);
  return sceneryStatus(window.lab.frame);
 });
 assert.deepEqual(scenery,{key:'flugelField',file:'flugel-field-background-v1.png',state:'ready'});

 const ready=await at('FL02',57,88);
 const landing=ready.boss.landing;
 await drive.walk(landing.right+42);
 const safeLeap=await read();
 assert.ok(safeLeap.actor.x-10>landing.right);
 await at('FL02',105,120);
 const air=await capture('air','FL02',(phase,labels)=>{
  assert.equal(phase.form,'airborne');
  assert.equal(phase.landing.x,landing.x);
  assert.ok(phase.y<480&&labels.includes('着地・追撃'));
 });
 const landed=await at('FL02',213,236);
 assert.deepEqual([landed.boss.x,landed.boss.y],[landing.x,480]);
 assert.equal(landed.actor.hp,safeLeap.actor.hp);

 const warning=await at('FL03',62,95);
 const lane=warning.boss.flugel.wave;
 const side=Math.sign((lane.left+lane.right)/2-warning.boss.x);
 await drive.walk(warning.boss.x-side*72);
 const outside=await read();
 assert.ok(side<0?outside.actor.x-10>lane.right:outside.actor.x+10<lane.left);
 await at('FL03',134,145);
 const thunder=await capture('thunder','FL03',(phase,labels)=>{
  assert.deepEqual(phase.flugel.wave,{...lane,active:true});
  assert.equal(phase.flugel.mode,'electro');
  assert.ok(labels.includes('招雷'));
 });
 await at('FL03',195,210);
 const wind=await capture('orb','FL03',(phase,labels)=>{
  assert.deepEqual([phase.flugel.mode,phase.flugel.orb.layers],['anemo',2]);
  assert.ok(phase.flugel.orb.remainingTicks>0&&labels.includes('使風'));
 });
 const expired=await at('FL03',326,347);
 assert.equal(expired.boss.flugel.orb,undefined);
 assert.equal(expired.boss.flugel.interrupted,false);
 await at('FL03',350,364);
 const sweep=await capture('sweep','FL03',(phase,labels)=>{
  assert.equal(phase.flugel.orb,undefined);
  assert.deepEqual([phase.flugel.wave.element,phase.flugel.wave.active],['anemo',true]);
  assert.ok(labels.includes('使風'));
 });
 const recovery=await at('FL03',385,420);
 assert.equal(recovery.actor.hp,outside.actor.hp);
 assert.ok(recovery.boss.recoveryTicks>0);
 await face(recovery.boss.x);
 const counter=await strike(recovery.boss.hp,'recover');
 for(const id of [road,hub])await drive.cross(id);
 const partial=await saveProgress();
 assert.ok(partial.fieldBosses[boss].hp>0&&partial.fieldBosses[boss].hp<=counter.boss.hp);
 await fs.writeFile(path.join(out,'mid-fight.json'),JSON.stringify(partial,null,2)+'\n');
 await page.locator('#loadProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存した進行で町から再開'));
 await drive.waitNode(hub);
 const finishAttack=await gear(['weapon_equip:traveler:'+weapon],weapon);
 await enter();
 await drive.walk(510);
 const reload=await read();
 assert.equal(reload.boss.hp,partial.fieldBosses[boss].hp);
 assert.equal(reload.boss.form,'idle');
 assert.equal(reload.boss.flugel.orb,undefined);
 await drive.walk(848);

 const opened=await at('FL03',194,217);
 const target=opened.boss.flugel.orb;
 assert.equal(target.layers,2);
 const orbSide=Math.sign(target.x-opened.boss.x);
 await drive.walk(target.x+orbSide*66);
 await face(target.x);
 const aimed=await read();
 assert.ok(Math.abs(aimed.actor.x-aimed.boss.x)>131&&Math.abs(aimed.actor.x-target.x)<115);
 await page.evaluate(()=>{
  window.flugelOrbLayers=[2];
  const collect=()=>{
   const orb=window.lab.frame.fieldBoss?.flugel?.orb;
   if(!orb)return;
   if(window.flugelOrbLayers.at(-1)!==orb.layers)window.flugelOrbLayers.push(orb.layers);
   requestAnimationFrame(collect);
  };
  requestAnimationFrame(collect);
 });
 await page.keyboard.down('KeyJ');
 try{
  await page.waitForFunction(()=>window.lab.frame.fieldBoss?.flugel?.interrupted,null,{timeout:3400});
 }finally{await page.keyboard.up('KeyJ')}
 const down=await read();
 const layers=await page.evaluate(()=>window.flugelOrbLayers);
 assert.deepEqual(layers,[2,1]);
 assert.equal(down.boss.flugel.orb,undefined);
 assert.equal(down.boss.flugel.wave,undefined);
 assert.equal(down.boss.hp,opened.boss.hp);
 assert.ok(down.boss.tick<=324&&down.boss.recoveryTicks>0&&down.boss.form==='recover');
 assert.deepEqual([down.mora,down.progression.killXp],[opened.mora,opened.progression.killXp]);
 await canvas.screenshot({path:path.join(out,'interrupted-png.png')});

 await drive.walk(down.boss.x+orbSide*71);
 await face(down.boss.x);
 await strike(down.boss.hp,'recover',true);
 const defeated=await read();
 assert.equal(defeated.returns,0);
 const reward={xp:defeated.progression.killXp-reload.progression.killXp,mora:defeated.mora-reload.mora};
 assert.ok(reward.xp>0);
 assert.equal(reward.mora,540);
 await drive.count(quest,1);
 for(const id of [road,hub])await drive.cross(id);
 assert.equal(await gear(['artifact_equip:'+feather.id],weapon),originalAttack);
 const pre=await read();
 await drive.report(quest);
 const post=await read();
 assert.deepEqual([post.progression.questXp-pre.progression.questXp,post.mora-pre.mora],[10400,710]);
 const saved=await saveProgress();
 assert.deepEqual(saved.weapons,input.weapons);
 assert.deepEqual(saved.loadout,input.loadout);
 assert.deepEqual(equipment(saved),equipment(input));
 const checkpoint=path.join(out,'complete.json');
 await fs.writeFile(checkpoint,JSON.stringify(saved,null,2)+'\n');
 const fresh=await browser.newPage();
 fresh.on('pageerror',error=>errors.push(error.message));
 await importSave(fresh,checkpoint);
 const restored=await stored(fresh);
 assert.equal(restored.endgame.bosses[boss].clears,1);
 assert.deepEqual(restored.endgame.bosses['boss-24111101'],input.endgame.bosses['boss-24111101']);
 assert.deepEqual(restored.endgame.weekly,input.endgame.weekly);
 assert.equal(restored.story.quests[quest].status,'complete');
 assert.equal(reports(restored),reports(input)+1);
 assert.deepEqual(errors,[]);
 const result={inputSha256:createHash('sha256').update(bytes).digest('hex'),level:defeated.progression.level,
  journeys:drive.journeys,gear:{trialAttack,finishAttack,originalAttack},scenery,
  leap:{x:landing.x,airTicks:36,heroDamage:safeLeap.actor.hp-landed.actor.hp},
  natural:{elements:['electro','anemo'],thunderLane:lane,heroDamage:outside.actor.hp-recovery.actor.hp,
   counterDamage:recovery.boss.hp-partial.fieldBosses[boss].hp,hpAfterReload:reload.boss.hp},
  interruption:{tick:down.boss.tick,orbLayersSeen:layers,unchangedBodyHp:down.boss.hp,noIndividualRewards:true},
  captures:{air,thunder,orb:wind,sweep},reward,reportReward:{xp:10400,mora:710},fieldClears:1,
  reported:reports(restored),priorWeeklyRecordsPreserved:true,returns:defeated.returns,errors};
 await fs.writeFile(path.join(out,'browser.json'),JSON.stringify(result,null,2)+'\n');
 console.log('Verified Flugel clear, quest report '+result.reported+' and eight pixel-identical transfers.');
}catch(error){
 const state=await read().catch(()=>null);
 const status=await page.locator('#status').textContent().catch(()=>null);
 console.error({node:state?.node,boss:state?.boss,x:state?.actor.x,y:state?.actor.y,hp:state?.actor.hp,status,errors});
 throw error;
}finally{await browser.close()}
