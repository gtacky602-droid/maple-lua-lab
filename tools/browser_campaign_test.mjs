import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './browser_waypoint_test.mjs';

const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const read=async path=>JSON.parse(await fs.readFile(path,'utf8'));
const storageKey='maple-lab.playtest-time.v1';

export async function runBrowserCampaign({previous,sourceName,output,start,play}) {
 await fs.mkdir(output,{recursive:true});
 const write=(name,data)=>fs.writeFile(output+'/'+name+'.json',JSON.stringify(data,null,2)+'\n');
 const previousReport=await read(previous+'/report.json');
 const sourceClock=await read(previous+'/playtest-time.json');
 const sourceFile=previous+'/'+sourceName;
 const sourceSha256=sha(await fs.readFile(sourceFile));
 assert.equal(sourceSha256,previousReport.destinationSha256);
 assert.equal(sourceClock.elapsedMs,previousReport.cumulativeWallMs);
 const carried=Object.entries((await read(sourceFile)).story.quests)
  .filter(([,q])=>q.status==='complete').map(([id])=>id);
 const resume=process.env.LAB_CAMPAIGN_RESUME==='1'?await read(output+'/resume.json'):null;
 if(resume)assert.equal(resume.sourceSha256,sourceSha256);

 const graph=await read('content/story-graph.json');
 const nodes=Object.fromEntries(graph.nodes.map(n=>[n.id,n]));
 const browser=await chromium.launch({channel:'chrome'});
 const page=await browser.newPage({viewport:{width:1280,height:940}});
 const drive=waypointDriver(page,nodes);
 const frame=()=>page.evaluate(()=>window.lab.frame);
 const focus=()=>page.evaluate(()=>document.activeElement.blur());
 const button=name=>page.getByRole('button',{name,exact:true});
 const clock=page.locator('#playtestTiming');
 const atlas=page.locator('#worldAtlas');
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(20000);

 const milestones=resume?.milestones??[];
 const data=resume?.data??{};
 let offset=resume?.elapsedLua??0, segmentStart=0;
 let stage='import checkpoint';
 const mark=async id=>{
  const f=await frame(), {level,total,questXp,killXp}=f.progression;
  const entry={id,node:f.story.node,luaSeconds:Math.round((offset+f.t-segmentStart)*100)/100,
   level,totalExp:total,questXp,killExp:killXp,kills:f.kills,returns:f.returns};
  milestones.push(entry);
  console.log(id,entry.node,'Lv'+entry.level,entry.totalExp+' EXP');
  return entry;
 };
 const marked=id=>milestones.findLast(row=>row.id===id);
 const hold=async(key,task)=>{
  await page.keyboard.down(key);
  try{return await task()}finally{await page.keyboard.up(key)}
 };
 const key=async code=>{await focus();await page.keyboard.press(code)};
 const cross=async(...ids)=>{for(const id of ids)await drive.cross(id)};
 const collect=async(x,label)=>{
  await drive.walk(x);
  await focus();
  const control=label?button('G：'+label):page.locator('#nearbyCargoGo');
  await control.click();
 };
 const wait=(fn,arg,timeout)=>page.waitForFunction(fn,arg,{timeout});
 const row=id=>page.locator(`[data-quest="${id}"]`);

 async function saveGame(name) {
  const response=page.waitForResponse(res=>res.ok()&&new URL(res.url()).pathname==='/api/frame'
   &&res.request().postDataJSON()?.checkpoint);
  await page.locator('#saveProgress').click();
  const packet=await (await response).json();
  assert.ok(packet.checkpoint);
  await wait(({key,checkpoint})=>{
   const stored=localStorage.getItem(key);
   return stored===JSON.stringify(checkpoint);
  },{key:'maple-lua-lab.checkpoint.v1',checkpoint:packet.checkpoint});
  const pending=page.waitForEvent('download');
  await page.locator('#exportSave').click();
  const file=await fs.readFile(await (await pending).path());
  assert.deepEqual(JSON.parse(file),packet.checkpoint);
  await fs.writeFile(output+'/'+name+'.json',file);
  return sha(file);
 }

 async function pauseClock(){
  await button('記録を一時停止').click();
  const pending=page.waitForEvent('download');
  await button('記録をJSONで保存').click();
  return fs.readFile(await (await pending).path());
 }

 async function checkpoint(id) {
  const entry=await mark(id);
  const clockBytes=await pauseClock();
  const name='checkpoint-'+id;
  const hash=await saveGame(name);
  await fs.writeFile(output+'/'+name+'-time.json',clockBytes);
  await write('resume',{sourceSha256,hash,clockHash:sha(clockBytes),name,milestones,data,
   node:entry.node,elapsedLua:entry.luaSeconds});
  await button('記録を再開').click();
 }

 async function quest(id,run) {
  if((await frame()).story.quests[id]?.status==='complete')return;
  stage=id;
  console.log('starting',id);
  if((await frame()).story.quests[id]?.status!=='active')await drive.accept(id);
  await row(id).getByRole('button',{name:'この依頼を追跡',exact:true}).click();
  await run();
  await drive.report(id);
  await checkpoint(id);
 }

 async function openMap(layer,region) {
  await key('KeyM');
  await atlas.waitFor();
  await atlas.locator('#atlasLayer').selectOption(layer);
  if(region)await atlas.locator('#atlasRegion').selectOption(region);
  await wait(({layer,region})=>{
   const map=window.lab.frame.worldMap;
   return map?.layer===layer&&(!region||map.region===region);
  },{layer,region});
 }

 const select=async id=>{
  await atlas.locator('#atlasField').selectOption(id);
  await wait(id=>window.lab.frame.worldMap?.selected?.id===id,id);
  return (await frame()).worldMap.guide;
 };
 const closeMap=async()=>{
  await atlas.locator('#atlasClose').click();
  await atlas.waitFor({state:'hidden'});
 };

 async function finish({node,name,level,quests,nextQuest}) {
  stage='verify arrival and reload';
  const arrived=await mark(node);
  assert.equal(arrived.level,level);
  assert.equal(arrived.returns,0);
  const timing=JSON.parse(await pauseClock());
  assert.equal(timing.startedAt,sourceClock.startedAt);
  for(const segment of sourceClock.segments.filter(row=>row.band<start.level)){
   assert.deepEqual(timing.segments.find(row=>row.band===segment.band&&row.node===segment.node),segment);
  }
  assert.equal(Object.values(timing.totals).reduce((sum,ms)=>sum+ms,0),timing.elapsedMs);
  const bands=[...new Set(timing.segments.map(row=>row.band))].sort((a,b)=>a-b);
  assert.ok(bands.includes(level));
  const activityWallMs=Object.fromEntries(Object.entries(timing.totals).map(([kind,ms])=>[kind,ms-sourceClock.totals[kind]]));
  assert.ok(Object.values(activityWallMs).every(ms=>ms>=0));
  await write('playtest-time',timing);
  const destinationSha256=await saveGame(name);
  await page.locator('#game').screenshot({path:output+'/'+node+'.png'});
  await page.reload();
  await wait(()=>window.lab?.frame);
  await page.locator('#loadProgress').click();
  await drive.waitNode(node);
  const restored=await frame();
  assert.equal(restored.progression.total,arrived.totalExp);
  for(const id of [...carried,...quests]){
   assert.equal(restored.story.quests[id].status,'complete',id);
   assert.equal(restored.story.quests[id].cycles,1,id);
  }
  assert.deepEqual(await page.evaluate(key=>JSON.parse(sessionStorage.getItem(key)),storageKey),timing);
  await drive.accept(nextQuest);
  assert.deepEqual(errors,[]);
  const result={sourceSha256,destinationSha256,milestones,quests,carried,level,
   wallMs:timing.elapsedMs-sourceClock.elapsedMs,activityWallMs,cumulativeWallMs:timing.elapsedMs,
   bands,resumed:Boolean(resume),restored:true,nextQuest,...data};
  await write('report',result);
  console.log('Arrival verified:',node,'Lv'+level,result.wallMs+' ms',result.cumulativeWallMs+' cumulative ms',arrived.totalExp+' EXP');
  return result;
 }

 try{
  await page.goto(process.env.LAB_URL||'http://127.0.0.1:8769/');
  await wait(()=>window.lab?.frame);
  const file=resume?output+'/'+resume.name+'.json':sourceFile;
  const timeFile=resume?output+'/'+resume.name+'-time.json':previous+'/playtest-time.json';
  if(resume){
   assert.equal(sha(await fs.readFile(file)),resume.hash);
   assert.equal(sha(await fs.readFile(timeFile)),resume.clockHash);
  }
  await page.locator('#importSave').setInputFiles(file);
  await drive.waitNode(resume?.node??start.node);
  const initial=(await frame()).progression;
  assert.equal(initial.total,resume?milestones.at(-1).totalExp:previousReport.milestones.at(-1).totalExp);
  assert.equal(initial.level,resume?milestones.at(-1).level:start.level);
  await clock.locator('summary').click();
  await page.locator('#playtestImport').setInputFiles(timeFile);
  await button('記録を再開').click();
  segmentStart=(await frame()).t;
  if(!resume)await mark('start');
  await play({page,drive,button,frame,focus,key,hold,wait,cross,collect,quest,mark,marked,checkpoint,
   openMap,select,closeMap,data,finish,stage:name=>{stage=name},shot:name=>page.locator('#game').screenshot({path:output+'/'+name+'.png'})});
 }catch(error){
  const f=await frame().catch(()=>null);
  await write('failure',{stage,error:String(error),milestones,data,errors,state:f&&{
   node:f.story.node,notice:f.storyNotice,quest:f.story.quests[stage],portal:f.storyNearbyPortal,
   actors:f.actors.map(({id,x,y,hp,maxhp})=>({id,x,y,hp,maxhp})),progression:f.progression}});
  await page.screenshot({path:output+'/failure.png'}).catch(()=>{});
  throw error;
 }finally{await browser.close()}
}
