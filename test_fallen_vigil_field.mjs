import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {captureRectTransfer} from './tools/browser_rect_transfer.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const source=process.env.VIGIL_EARNED_SAVE??'work/earned-moongecko/complete.json';
const out=process.env.VIGIL_OUTPUT??'work/earned-vigil';
const url=process.env.LAB_URL??'http://127.0.0.1:51375/';
const bytes=await fs.readFile(source),input=JSON.parse(bytes);
const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const [hub,arena]=['dornman-camp','windrest-vigil-court'];
const boss='boss-24111101',quest='fallen-vigil-commission',sprite='fallen-vigil-field-poses-source-v1.png';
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
 await drive.cross(arena);
}

async function at(move,first,last=552){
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

async function skills(first,second){
 const pick=index=>page.getByLabel('枠'+index+'の1番目',{exact:true});
 if(!await pick(1).isVisible())await page.getByText('スキル装着・全100技の制作状況',{exact:true}).click();
 await pick(1).selectOption(first);
 await pick(2).selectOption(second);
 await page.locator('#applySlots').click();
 await page.waitForFunction(([first,second])=>{
  const slots=window.lab.frame.loadout;
  return slots[0][0]===first&&slots[1][0]===second;
 },[first,second]);
}

async function record(index,key,element,last){
 await page.keyboard.press(key);
 await page.waitForFunction(([index,element])=>
  window.lab.frame.fieldBoss?.vigil?.records[index]===element,[index,element],{timeout:3800});
 const state=await read();
 assert.ok(state.boss.tick<last);
 return state.boss.tick;
}

async function starsBroken(predicate){
 await page.keyboard.down('KeyJ');
 try{await page.waitForFunction(predicate,null,{timeout:3800});}
 finally{await page.keyboard.up('KeyJ')}
}

try{
 await importSave(page,source);
 await drive.waitNode('nod-town');
 await drive.warp('mond-town');
 await drive.cross('mond-road');
 await drive.cross(hub);
 const originalAttack=(await read()).actor.atk;
 const trialAttack=await gear(['artifact_remove:'+feather.id,'weapon_equip:traveler:SW04'],'SW04');
 assert.ok(trialAttack>0&&trialAttack<originalAttack/4);
 await skills('SK21','SK17');
 await drive.accept(quest);
 await enter();
 await drive.walk(855);
 const initial=await read();
 assert.deepEqual([initial.progression.level,initial.boss.maxhp,initial.boss.draftMoves],[200,700,undefined]);
 const scenery=await page.evaluate(async()=>{
  const {loadScenery,sceneryStatus}=await import('./scenery.js');
  await loadScenery(window.lab.frame);
  return sceneryStatus(window.lab.frame);
 });
 assert.deepEqual(scenery,{key:'vigilField',file:'fallen-vigil-field-background-v1.png',state:'ready'});

 const ready=await at('FV02',56,90);
 const landing=ready.boss.landing;
 await drive.walk(landing.right+38);
 const safe=await read();
 assert.ok(safe.actor.x-10>landing.right);
 const thrown=await at('FV02',115,126);
 assert.equal(thrown.boss.y,448);
 assert.equal(thrown.boss.form,'attack');
 await at('FV02',155,173);
 const air=await capture('air','FV02',(phase,labels)=>{
  assert.equal(phase.form,'airborne');
  assert.equal(phase.landing.x,landing.x);
  assert.ok(phase.y<448&&labels.includes('着地'));
 });
 const landed=await at('FV02',193,218);
 assert.deepEqual([landed.boss.x,landed.boss.y],[landing.x,480]);
 assert.equal(landed.actor.hp,safe.actor.hp);

 const scan=await at('FV03',62,90);
 const side=Math.sign(scan.actor.x-scan.boss.x);
 await face(scan.boss.x);
 const record1=await record(0,'Digit1','pyro',132);
 await at('FV03',135,165);
 const record2=await record(1,'Digit2','hydro',204);
 await drive.walk(scan.boss.x+side*115);
 await face(scan.boss.x);
 await at('FV03',218,241);
 const pair=await capture('pair','FV03',(phase,labels)=>{
  assert.deepEqual(phase.vigil.stars.map(star=>[star.element,star.layers]),[['pyro',2],['hydro',2]]);
  assert.ok(labels.includes('炎')&&labels.includes('水'));
 });
 await starsBroken(()=>window.lab.frame.fieldBoss?.vigil?.stars?.[0]?.layers===0);
 const first=await read();
 assert.ok(first.boss.tick<288&&first.boss.vigil.stars[1].layers===2);
 const skipped=await at('FV03',290,302);
 assert.ok(skipped.boss.vigil.stars.every(star=>!star.active));
 assert.equal(skipped.actor.hp,first.actor.hp);
 const safeX=scan.boss.x-side*70;
 await drive.walk(safeX);
 const outside=await read();
 const remaining=outside.boss.vigil.stars[1];
 assert.ok(side<0?outside.actor.x-10>remaining.right:outside.actor.x+10<remaining.left);
 await at('FV03',362,371);
 const release=await capture('release','FV03',(phase,labels)=>{
  assert.deepEqual(phase.vigil.stars.map(star=>star.active),[false,true]);
  assert.ok(labels.includes('2')&&!labels.includes('1'));
 });
 const recovery=await at('FV03',409,450);
 assert.equal(recovery.actor.hp,outside.actor.hp);
 assert.ok(recovery.boss.recoveryTicks>0);
 await face(recovery.boss.x);
 const counter=await strike(recovery.boss.hp,'recover');
 await drive.cross(hub);
 const partial=await saveProgress();
 assert.ok(partial.fieldBosses[boss].hp>0&&partial.fieldBosses[boss].hp<=counter.boss.hp);
 await fs.writeFile(path.join(out,'mid-fight.json'),JSON.stringify(partial,null,2)+'\n');
 await page.locator('#loadProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存した進行で町から再開'));
 await drive.waitNode(hub);
 const finishAttack=await gear(['weapon_equip:traveler:'+weapon],weapon);
 await enter();
 await drive.walk(505);
 const reload=await read();
 assert.equal(reload.boss.hp,partial.fieldBosses[boss].hp);
 assert.equal(reload.boss.form,'idle');
 assert.equal(reload.boss.vigil,undefined);
 await drive.walk(850);

 const opened=await at('FV03',217,248);
 const [near,far]=opened.boss.vigil.stars;
 const starSide=Math.sign(far.x-near.x);
 assert.deepEqual([near.element,far.element],['none','none']);
 assert.deepEqual([near.layers,far.layers],[2,2]);
 await drive.walk(far.x-starSide*82);
 await face(far.x);
 const aimed=await read();
 assert.ok((aimed.actor.x-opened.boss.x)*starSide>70&&(far.x-aimed.actor.x)*starSide>20);
 await starsBroken(()=>window.lab.frame.fieldBoss?.form==='down');
 const down=await read();
 assert.equal(down.boss.vigil.stars,undefined);
 assert.equal(down.boss.hp,opened.boss.hp);
 assert.ok(down.boss.tick<=396&&down.boss.recoveryTicks>0);
 assert.deepEqual([down.mora,down.progression.killXp],[opened.mora,opened.progression.killXp]);
 await canvas.screenshot({path:path.join(out,'interrupted-png.png')});

 await drive.walk(down.boss.x+starSide*71);
 await face(down.boss.x);
 await strike(down.boss.hp,'down',true);
 const defeated=await read();
 assert.equal(defeated.returns,0);
 const reward={xp:defeated.progression.killXp-reload.progression.killXp,mora:defeated.mora-reload.mora};
 assert.ok(reward.xp>0);
 assert.equal(reward.mora,155);
 await drive.count(quest,1);
 await drive.cross(hub);
 await skills(input.loadout[0][0],input.loadout[1][0]);
 assert.equal(await gear(['artifact_equip:'+feather.id],weapon),originalAttack);
 const pre=await read();
 await drive.report(quest);
 const post=await read();
 assert.deepEqual([post.progression.questXp-pre.progression.questXp,post.mora-pre.mora],[1400,220]);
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
 assert.deepEqual(restored.endgame.bosses['boss-26302101'],input.endgame.bosses['boss-26302101']);
 assert.deepEqual(restored.endgame.weekly,input.endgame.weekly);
 assert.equal(restored.story.quests[quest].status,'complete');
 assert.equal(reports(restored),reports(input)+1);
 assert.deepEqual(errors,[]);
 const result={inputSha256:createHash('sha256').update(bytes).digest('hex'),level:defeated.progression.level,
  journeys:drive.journeys,gear:{trialAttack,finishAttack,originalAttack},scenery,
  descent:{x:landing.x,spearY:thrown.boss.y,airTicks:36,heroDamage:safe.actor.hp-landed.actor.hp},
  natural:{recorded:['pyro','hydro'],recordTicks:[record1,record2],firstStarBrokenAt:first.boss.tick,
   secondStarRemained:true,secondStarDamage:outside.actor.hp-recovery.actor.hp,
   counterDamage:recovery.boss.hp-partial.fieldBosses[boss].hp,hpAfterReload:reload.boss.hp},
  interruption:{tick:down.boss.tick,starsBroken:2,unchangedBodyHp:down.boss.hp,noIndividualRewards:true},
  captures:{air,pair,release},reward,reportReward:{xp:1400,mora:220},fieldClears:1,
  reported:reports(restored),priorWeeklyRecordsPreserved:true,returns:defeated.returns,errors};
 await fs.writeFile(path.join(out,'browser.json'),JSON.stringify(result,null,2)+'\n');
 console.log('Verified Fallen Vigil clear, quest report '+result.reported+' and six pixel-identical transfers.');
}catch(error){
 const state=await read().catch(()=>null);
 const status=await page.locator('#status').textContent().catch(()=>null);
 console.error({node:state?.node,boss:state?.boss,x:state?.actor.x,y:state?.actor.y,hp:state?.actor.hp,status,errors});
 throw error;
}finally{await browser.close()}
