import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {backgroundAt,tierValues,waitForDraw} from './browser_scenery_draws.mjs';

const read=async file=>JSON.parse(await fs.readFile(file,'utf8'));

export async function weeklyBackdropSources(){
 const {weeklyBosses}=await read('content/weekly-boss-spawns.json');
 const rooms=weeklyBosses.flatMap(boss=>[boss.node,boss.innerNode].filter(Boolean));
 const sources={};
 for(const manifest of (await fs.readdir('assets')).filter(file=>file.endsWith('-background-generation.json'))){
  for(const entry of (await read('assets/'+manifest)).scenes??[]){
   if(entry.phase)continue;
   for(const id of [entry.node,...(entry.sharedNodes??[])]){
    if(!rooms.includes(id))continue;
    assert.ok(!sources[id],'More than one default backdrop for '+id);
    sources[id]=entry.source;
   }
  }
 }
 assert.deepEqual(Object.keys(sources).sort(),rooms.sort());
 return sources;
}

export async function captureWeeklyBackdrop(page,id,source,output,{entrance,pairedRoom}={}){
 const tierPicker=page.locator('#playBackgroundTier');
 const initialTier=await tierPicker.inputValue();
 const draws={},mapDraws={};
 const current=()=>page.evaluate(()=>({
  node:window.lab.frame.story.node,
  t:window.lab.frame.t,
  boss:window.lab.frame.weeklyBoss,
 }));
 const start=await current();
 assert.equal(start.node,id);
 assert.ok(start.boss?.hp>0,id+' boss not active');
 const errors=[];
 for(const tier of [0,...tierValues]){
  await tierPicker.selectOption(String(tier));
  await waitForDraw(page,'game',backgroundAt(source,tier));
  draws[tier]=await page.evaluate(()=>window.sceneryDraws.game);
  if(tier===0||tier===4096)await page.locator('#game').screenshot({path:output+'/'+id+'-game-'+tier+'.png'});
 }
 await tierPicker.selectOption('4096');
 await waitForDraw(page,'game',backgroundAt(source,4096));
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.press('KeyM');
 await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,id);
 const link=page.locator('#atlasBackgroundCompare');
 await link.waitFor();
 assert.ok((await link.getAttribute('href')).includes('tier=4096'),id);
 const [viewer]=await Promise.all([page.waitForEvent('popup'),link.click()]);
 viewer.on('pageerror',e=>errors.push(e.message));
 const ready=(id,source,tier)=>viewer.waitForFunction(({id,source,tier})=>{
  const m=window.mapArt;
  return m?.node===id&&m.backgroundFile===source&&m.backgroundState==='ready'&&
    m.decodedBackgroundRectangles===tier&&!m.backgroundFallback;
 },{id,source,tier});
 try{
  await ready(id,source,4096);
  await waitForDraw(viewer,'png',draws[0]);
  for(const tier of tierValues){
   await viewer.selectOption('#backgroundTier',String(tier));
   await ready(id,source,tier);
   await waitForDraw(viewer,'rect',draws[tier]);
   mapDraws[tier]=await viewer.evaluate(()=>window.sceneryDraws.rect);
   if(tier===4096)await viewer.locator('main').screenshot({path:output+'/'+id+'-map-4096.png'});
  }
  if(pairedRoom){
   await viewer.selectOption('#backgroundTier','4608');
   await ready(id,source,4608);
   const transfer=viewer.locator('#battleTransferGuide a');
   await transfer.click();
   await ready(pairedRoom.id,pairedRoom.source,4608);
   await waitForDraw(viewer,'rect',backgroundAt(pairedRoom.source,4608));
  }
 }finally{
  await viewer.close();
  await page.bringToFront();
 }
 await page.keyboard.press('Escape');
 await page.locator('#worldAtlas').waitFor({state:'hidden'});
 await tierPicker.selectOption(initialTier);
 await waitForDraw(page,'game',draws[initialTier]);
 assert.deepEqual(await current(),start);
 assert.deepEqual(errors,[]);
 const {id:boss,hp,maxhp,phase}=start.boss;
 const record={node:id,boss,hp,maxhp,phase,entrance,pairedRoom,source,draws,mapDraws};
 await fs.writeFile(output+'/'+id+'.json',JSON.stringify(record,null,2)+'\n');
 return record;
}
