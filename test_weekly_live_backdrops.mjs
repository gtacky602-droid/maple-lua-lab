import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {instrumentSceneryDraws} from './tools/browser_scenery_draws.mjs';
import {holdPortalFrame,waypointDriver} from './tools/browser_waypoint_test.mjs';
import {captureWeeklyBackdrop,weeklyBackdropSources} from './tools/browser_weekly_backdrops.mjs';

const read=async path=>JSON.parse(await fs.readFile(path,'utf8'));
const output=process.env.LAB_WEEKLY_BACKDROPS_OUTPUT||'work/weekly-live-backdrops';
const base=process.env.LAB_URL||'http://127.0.0.1:9117/';
const savePath='evidence/stygian-tier-expedition-save.json';
const saveBytes=await fs.readFile(savePath);
const save=JSON.parse(saveBytes);
const {weeklyBosses}=await read('content/weekly-boss-spawns.json');
const {nodes:graph}=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.map(n=>[n.id,n]));
const sources=await weeklyBackdropSources();
const openingProof=await read('evidence/weekly-opening-poses-lua.json');
const paths={
 ...Object.fromEntries(Object.entries(openingProof).map(([key,proof])=>[key,proof.approach])),
 surveyor:['liyue-harbor'],loom:['liyue-harbor'],game_before_gate:['mond-town']
};

await fs.mkdir(output,{recursive:true});
const active=process.env.LAB_WEEKLY_BACKDROP_ARENAS?.split(',');
const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
try{
 for(const spec of weeklyBosses){
  if(active&&!active.includes(spec.controller))continue;
  const {id:boss,node:id,controller,innerNode}=spec,[waypoint,...trail]=paths[controller];
  assert.ok(save.weeklyBosses[boss].hp>0&&!save.weeklyBosses[boss].waitTicks,boss);
  const context=await browser.newContext({viewport:{width:1360,height:940}});
  const errors=[];
  context.on('page',page=>page.on('pageerror',e=>errors.push(e.message)));
  await instrumentSceneryDraws(context);
  try{
   const page=await context.newPage();
   const drive=waypointDriver(page,nodes,{walkTimeout:25000});
   await page.goto(base);
   await page.waitForFunction(()=>window.lab?.frame);
   await page.locator('#importSave').setInputFiles(savePath);
   await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
   if(await drive.node()!==waypoint)await drive.warp(waypoint);
   for(const through of trail)await drive.cross(through);
   await holdPortalFrame(page);
   await drive.cross(id);
   const result=await captureWeeklyBackdrop(page,id,sources[id],output,{
    entrance:drive.journeys,pairedRoom:innerNode?{id:innerNode,source:sources[innerNode]}:undefined,
   });
   assert.equal(result.boss,boss);
   assert.deepEqual(await page.evaluate(()=>window.lab.frame.endgame.weekly),save.endgame.weekly);
   assert.deepEqual(errors,[]);
   console.log(id+' live '+Object.keys(result.draws).length+' / map '+Object.keys(result.mapDraws).length);
  }finally{
   await context.close();
  }
 }
 assert.deepEqual(await fs.readFile(savePath),saveBytes);
 if(!active)await fs.writeFile(output+'/save-digest.json',JSON.stringify({
  path:savePath,sha256:createHash('sha256').update(saveBytes).digest('hex'),
  level:200,openings:weeklyBosses.length,weeklyRecords:Object.keys(save.endgame.weekly).length,
 },null,2)+'\n');
}finally{
 await browser.close();
}
