import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const directory='work/regional-hunt-pace';
const output=directory+'/browser';
const base=process.env.LAB_URL||'http://127.0.0.1:9117/';
const {nodes:graph}=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.map(node=>[node.id,node]));
const seconds=20;
await fs.mkdir(output,{recursive:true});
const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});

async function sample(fixture,mode){
 const {stage,parent,startX,save}=fixture;
 const page=await browser.newPage({viewport:{width:1280,height:900}});
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 const drive=waypointDriver(page,nodes);
 const sampleFrame=()=>page.evaluate(()=>{
  const f=window.lab.frame;
  const actor=f.actors.find(a=>a.id===f.active);
  return {time:f.t,kills:f.kills,killExp:f.progression.killXp,level:f.progression.level,
   atk:f.actors.map(a=>a.atk),actors:f.actors.length,x:actor.x,actor:f.active,
   allyFireHeld:!!f.holdAllyFire,auto:f.auto,returns:f.returns,node:f.story.node,field:f.total};
 });
 const waitTime=time=>page.waitForFunction(time=>window.lab.frame.t>=time,time);
 try{
  await page.goto(base);
  await page.waitForFunction(()=>window.lab?.frame);
  await page.locator('#importSave').setInputFiles({
   name:stage+'.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(save)),
  });
  await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
  if(await drive.node()!==parent)await drive.warp(parent);
  await drive.cross(stage);
  if(startX!==null)await drive.walk(startX);
  const start=await sampleFrame();
  assert.equal(start.level,save.progression.level);
  assert.equal(start.auto,false);
  assert.equal(start.allyFireHeld,false);
  assert.equal(start.actors,2);
  await page.locator('#game').click();
  if(mode==='auto'){
   await page.locator('#auto').click();
   await page.waitForFunction(()=>window.lab.frame.auto);
   const started=await sampleFrame();
   await waitTime(started.time+seconds);
   await page.locator('#game').screenshot({path:output+'/'+stage+'-auto.png'});
   const end=await sampleFrame();
   assert.ok(end.auto&&end.kills>started.kills&&end.killExp>started.killExp);
   assert.equal(end.node,stage);
   assert.deepEqual(errors,[]);
   return {start:started,end};
  }

  let direction='KeyD';
  await page.keyboard.down('KeyJ');
  await page.keyboard.down(direction);
  let end;
  try{
   while(true){
    end=await sampleFrame();
    if(end.time-start.time>=seconds)break;
    const next=end.x>=1150?'KeyA':end.x<=160?'KeyD':direction;
    if(next!==direction){
     await page.keyboard.up(direction);
     await page.keyboard.down(next);
     direction=next;
    }
    await waitTime(end.time+.2);
   }
  }finally{
   await page.keyboard.up(direction);
   await page.keyboard.up('KeyJ');
  }
  await page.locator('#game').screenshot({path:output+'/'+stage+'-normal.png'});
  assert.ok(!end.auto&&end.kills>start.kills&&end.killExp>start.killExp);
  assert.equal(end.node,stage);
  assert.deepEqual(errors,[]);
  return {start,end};
 }finally{
  await page.close();
 }
}

try{
 const latest=[];
 for(const [region,stage] of [['natlan','natlan-terrace-red-clay'],['nod','winter-frontier-switchback']]){
  const raw=await fs.readFile(directory+'/'+region+'/'+stage+'-entry.json');
  const fixture=JSON.parse(raw);
  const [normal,auto]=await Promise.all([sample(fixture,'normal'),sample(fixture,'auto')]);
  for(const key of ['atk','level','actor','field','allyFireHeld']){
   assert.deepEqual(normal.start[key],auto.start[key],stage+' '+key);
  }
  for(const {start,end} of [normal,auto])assert.equal(end.returns,start.returns);
  latest.push({stage,checkpointSha256:createHash('sha256').update(raw).digest('hex'),normal,auto});
  console.log(stage+' Chrome: normal and auto, same party and entry');
 }
 await fs.writeFile(output+'/regional-hunt-pace-browser.json',JSON.stringify({seconds,fields:latest},null,2)+'\n');
}finally{
 await browser.close();
}
