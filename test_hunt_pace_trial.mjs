import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const output='work/hunt-pace-trial';
const base=process.env.LAB_URL||'http://127.0.0.1:51394/';
const stage='winter-frontier-switchback';
const raw=await fs.readFile('work/regional-hunt-pace/nod/'+stage+'-entry.json');
const fixture=JSON.parse(raw);
const {nodes:graph}=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.map(node=>[node.id,node]));
const browser=await chromium.launch({channel:'chrome'});
await fs.mkdir(output,{recursive:true});
try{
 const page=await browser.newPage({viewport:{width:1280,height:900}});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 const info=await page.request.get(base+'api/lab-info');
 assert.deepEqual(await info.json(),{draftBalance:false,draftFieldMoves:false,huntPaceTrial:'combined'});
 const ranked=await page.request.post(base+'api/frame',{data:{rankedStart:true,steps:0}});
 assert.equal(ranked.status(),400);
 await page.goto(base);
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles({
  name:'winter-hunt.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(fixture.save)),
 });
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
 const drive=waypointDriver(page,nodes,{walkTimeout:25000});
 assert.equal(await drive.node(),fixture.parent);
 await drive.cross(stage);
 await drive.walk(fixture.startX);
 const note=page.locator('#huntPaceTrial');
 const trialLabel=await note.innerText();
 assert.match(trialLabel,/再出現 24秒.*自動戦闘で狩場を往復/);
 assert.equal(await page.locator('#expRanking').isHidden(),true);
 const frame=()=>page.evaluate(()=>{
  const f=window.lab.frame,a=f.actors.find(a=>a.id===f.active);
  return {x:a.x,time:f.t,kills:f.kills,xp:f.progression.killXp,returns:f.returns,auto:f.auto,field:f.story.node};
 });
 const start=await frame();
 await page.locator('#auto').click();
 await page.waitForFunction(()=>{
  const f=window.lab.frame;
  return f.auto&&f.actors.find(a=>a.id===f.active).x>=1400;
 },undefined,{timeout:90000});
 const east=await frame();
 await page.locator('#game').screenshot({path:output+'/winter-east.png'});
 await page.waitForFunction(()=>{
  const f=window.lab.frame;
  return f.auto&&f.actors.find(a=>a.id===f.active).x<=330;
 },undefined,{timeout:90000});
 const west=await frame();
 await page.locator('#auto').click();
 await page.waitForFunction(()=>!window.lab.frame.auto);
 const end=await frame();
 assert.equal(end.field,stage);
 assert.ok(west.kills>start.kills&&west.xp>start.xp);
 assert.equal(end.returns,start.returns);
 assert.deepEqual(errors,[]);
 const checkpointSha256=createHash('sha256').update(raw).digest('hex');
 let campaign;
 if(process.argv.includes('--campaign')){
  const file=output+'/campaign/nod/snezhnaya-save.json';
  const campaignSave=await fs.readFile(file);
  const expected=JSON.parse(campaignSave);
  await page.locator('#importSave').setInputFiles(file);
  await page.waitForFunction(()=>window.lab.frame.story?.node==='snezhnaya-hub'&&window.lab.frame.progression?.level===140);
  const savedFrame=await page.evaluate(()=>window.lab.frame);
  assert.deepEqual(savedFrame.progression,expected.progression);
  const reported=Object.entries(expected.story.quests).filter(([,quest])=>quest.status==='complete');
  for(const [id,quest] of reported)assert.deepEqual(savedFrame.story.quests[id],quest,id);
  campaign={saveSha256:createHash('sha256').update(campaignSave).digest('hex'),
   level:savedFrame.progression.level,node:savedFrame.story.node,reportedQuests:reported.length};
 }
 assert.deepEqual(errors,[]);
 await fs.writeFile(output+'/browser.json',JSON.stringify({checkpointSha256,stage,start,east,west,end,
  rankedStartStatus:ranked.status(),trialLabel,campaign},null,2)+'\n');
 console.log('Chrome confirmed solo trial label, one full patrol, earned EXP and no ranking start.');
}finally{
 await browser.close();
}
