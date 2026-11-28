import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {compareFieldRectTransfer} from './tools/browser_rect_transfer.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const work='work/mondstadt-hypostasis-scenes';
const url=process.env.LAB_URL||'http://127.0.0.1:8769/';
const read=async name=>JSON.parse(await fs.readFile(name,'utf8'));
const routes=await read(work+'/route.json');
const proof=await read(work+'/proof.json');
const graph=await read('content/story-graph.json');
const roster=(await read('content/field-boss-spawns.json')).fieldBosses;
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const captures={
 anemo:{move:'FA02',start:120,end:165,label:'無相の風 落圧後'},
 electro:{move:'FE02',start:89,end:104,label:'無相の雷 ドリル突進'},
};

async function startFight(page,kind,moves,capture){
 await page.evaluate(({kind,moves,capture})=>{
  const held=new Set(),seen=new Set(),recovered=new Set();
  const start=window.lab.frame.t;
  let lastTime,lastMove,lastTick,pivot,captured=false,allyReleased=false;
  function hold(code,on){
   if(on===held.has(code))return;
   if(on)held.add(code);else held.delete(code);
   window.dispatchEvent(new KeyboardEvent(on?'keydown':'keyup',{code,bubbles:true,cancelable:true}));
  }
  function play(){
   const f=window.lab.frame,b=f.fieldBoss,a=f.actors[f.active-1];
   if(!b||b.phase==='respawn'||f.returns||f.t-start>150){
    for(const code of held)hold(code,false);
    window.earlyFieldResult={cleared:b?.phase==='respawn',seen:[...seen],recovered:[...recovered],
     hp:a.hp,returns:f.returns,seconds:+(f.t-start).toFixed(2)};
    return;
   }
   if(!f.paused&&f.t!==lastTime){
    lastTime=f.t;
    const move=moves.find(move=>move.id===b.move);
    if(lastMove!==b.move||lastTick>b.tick)pivot=undefined;
    lastMove=b.move;lastTick=b.tick;
    if(move)seen.add(move.id);
    if(move&&b.recovering)recovered.add(move.id);
    if(!captured&&b.move===capture.move&&b.tick>=capture.start&&b.tick<capture.end){
     captured=true;
     for(const code of held)hold(code,false);
     window.lab.action('pause');
     window.earlyFieldCapture=true;
     requestAnimationFrame(play);
     return;
    }
    const ready=recovered.size===moves.length;
    if(ready&&!allyReleased){
     allyReleased=true;
     if(f.holdAllyFire)window.lab.action('hold_ally_fire');
    }
    const dx=b.x-a.x,face=dx*a.dir>=0,side=dx>=0?-1:1;
    let direction=0,attack=false;
    if(move&&b.tick>=move.lock&&!b.recovering){
     if(pivot===undefined){
      if(kind==='electro'||move.pattern==='vortices')pivot=b.x-side*84;
      else pivot=a.x+side*99;
     }
     if(Math.abs(pivot-a.x)>8)direction=Math.sign(pivot-a.x);
    }else{
     const offset=b.x+side*81-a.x;
     direction=Math.abs(offset)>9?Math.sign(offset):!face?Math.sign(dx):0;
     attack=ready&&Math.abs(dx)<115&&face;
    }
    if(kind==='electro'&&attack){
     if(!a.cd.skill1)window.lab.action('skill1');
     if(!a.cd.skill2)window.lab.action('skill2');
    }
    hold('KeyA',direction<0);hold('KeyD',direction>0);hold('KeyJ',attack);
   }
   requestAnimationFrame(play);
  }
  requestAnimationFrame(play);
 },{kind,moves,capture});
}

async function verify(browser,arena,spec){
 const {route,saveKey:kind,entryLevel}=spec;
 const quest=kind+'-commission';
 const boss=roster.find(boss=>boss.node===arena);
 const page=await browser.newPage({viewport:{width:1280,height:940}});
 const drive=waypointDriver(page,nodes);
 const frame=()=>page.evaluate(()=>window.lab.frame);
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 const pause=async value=>{
  await page.evaluate(()=>document.activeElement.blur());
  await page.keyboard.press('KeyP');
  await page.waitForFunction(value=>window.lab.frame.paused===value,value);
 };
 try{
  await page.goto(url);
  await page.waitForFunction(()=>window.lab?.frame);
  await page.locator('#importSave').setInputFiles(work+'/'+kind+'-ready.json');
  await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
  await drive.waitNode(route[0]);
  const initial=await frame();
  assert.equal(initial.progression.level,entryLevel);
  assert.equal(initial.story.quests[quest].status,'active');
  if(!initial.holdAllyFire)await page.locator('#allyFire').click();
  await page.waitForFunction(()=>window.lab.frame.holdAllyFire);
  for(const node of route.slice(1))await drive.cross(node);
  await drive.walk(boss.home-91);
  await page.waitForFunction(id=>{
   const b=window.lab.frame.fieldBoss;
   return b?.move===id&&b.tick>=48&&b.tick<75;
  },boss.moves[0].id);
  await pause(true);
  const opening=await frame();
  assert.ok(opening.draws.filter(draw=>draw.kind==='boss_sprite').length>=7);
  const packed={warning:await compareFieldRectTransfer(page,kind+' 予告')};
  await startFight(page,kind,boss.moves,captures[kind]);
  await pause(false);
  await page.waitForFunction(()=>window.earlyFieldCapture&&window.lab.frame.paused,undefined,{timeout:35000});
  await page.locator('#game').screenshot({path:work+'/'+kind+'-live.png'});
  packed.mechanism=await compareFieldRectTransfer(page,captures[kind].label);
  await pause(false);
  await page.waitForFunction(()=>window.earlyFieldResult,undefined,{timeout:165000});
  const play=await page.evaluate(()=>window.earlyFieldResult);
  assert.ok(play.cleared,JSON.stringify(play));
  assert.equal(play.returns,0);
  assert.deepEqual(play.seen.sort(),proof[kind].moves);
  assert.deepEqual(play.recovered.sort(),proof[kind].recoveryLabels);
  const defeated=await frame();
  assert.deepEqual([defeated.progression.killXp-opening.progression.killXp,defeated.mora-opening.mora],proof[kind].rewards);
  await drive.count(quest,1);
  for(const node of route.slice(0,-1).reverse())await drive.cross(node);
  await drive.report(quest);
  await page.locator('#saveProgress').click();
  await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存しました'));
  const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
  assert.ok(saved.fieldBosses[boss.id].waitTicks>0);
  await page.locator('#loadProgress').click();
  await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('町から再開'));
  const restored=await frame();
  assert.equal(restored.story.quests[quest].status,'complete');
  assert.equal(restored.story.quests[quest].cycles,1);
  assert.equal(restored.endgame.bosses[boss.id].clears,1);
  assert.deepEqual(errors,[]);
  return {entryLevel,journeys:drive.journeys,play,packed,restored:true,cooldown:saved.fieldBosses[boss.id].waitTicks};
 }catch(error){
  const snapshot=await page.evaluate(()=>{
   const f=window.lab?.frame;
   return {node:f?.story?.node,boss:f?.fieldBoss,actor:f?.actors[0],play:window.earlyFieldResult};
  });
  console.error(kind,snapshot,errors);
  throw error;
 }finally{
  await page.close();
 }
}

const browser=await chromium.launch({headless:true,channel:'chrome',args:['--disable-accelerated-2d-canvas']});
try{
 const result={};
 for(const [arena,spec] of Object.entries(routes)){
  result[spec.saveKey]=await verify(browser,arena,spec);
  console.log(spec.saveKey,'all moves, commission, and packed frame comparisons passed');
 }
 await fs.writeFile(work+'/live-browser.json',JSON.stringify(result,null,2)+'\n');
}finally{
 await browser.close();
}
