import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const work='work/wavebinder-atlas-scenes';
const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const id='sne-mapped-works-wire',boss='boss-25134601';
const quest=graph.quests.find(quest=>quest.id===id);
const source=work+'/wire-ready.json',input=await fs.readFile(source);
const initial=JSON.parse(input);
assert.equal(initial.progression.level,153);
assert.equal(initial.endgame.bosses[boss].clears,1);

const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
try{
 const page=await browser.newPage({viewport:{width:1400,height:900}});
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 const drive=waypointDriver(page,nodes);
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:51557/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles(source);
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
 await drive.waitNode(quest.hub);
 await drive.accept(id);
 const questRow=page.locator(`[data-quest="${id}"]`);
 let preview;
 const scenery=[];

 for(const [i,step] of quest.itinerary.entries()){
  if(step.kind==='arrive'){
   await drive.cross(step.node);
   const background=await page.evaluate(async()=>{
    const {loadScenery,sceneryStatus}=await import('./scenery.js');
    const frame=window.lab.frame;
    await loadScenery(frame);
    return sceneryStatus(frame);
   });
   assert.equal(background.state,'ready');
   if(step.node==='sne-wp-106200'||step.node==='sne-wp-106201'){
    assert.deepEqual(background,{key:'novoFrozenWorks',file:'novo-frozen-works-background-v1.png',state:'ready'});
   }else{
    assert.notEqual(background.key,'novoFrozenWorks');
   }
   scenery.push({node:step.node,...background});
  }else{
   assert.equal(step.kind,'inspect');
   await questRow.getByRole('button',{name:'この依頼を追跡',exact:true}).click();
   const direct=page.locator('#trackedSurveyPoint');
   await direct.waitFor();
   await page.locator('#trackedQuestMap').click();
   const link=page.locator('#atlasQuestPoint');
   await link.waitFor();
   const before=await page.evaluate(id=>({
    count:window.lab.frame.story.quests[id].count,selected:window.lab.frame.worldMap.selected.id,
   }),id);
   assert.deepEqual(before,{count:i,selected:step.node});
   const [map]=await Promise.all([page.waitForEvent('popup'),link.click()]);
   await map.waitForFunction(node=>window.mapArt?.ready&&window.mapArt.node===node&&window.mapArt.background==='novoFrozenWorks'&&window.mapArt.backgroundState==='ready',step.node);
   const note=await map.locator('#surveyPointNote').innerText();
   assert.ok(note.includes(step.action)&&note.includes(`${step.x}, ${step.y}`),note);
   const point=await map.evaluate(({x,y})=>['png','rect'].map(id=>{
    const ctx=document.getElementById(id).getContext('2d');
    return [...ctx.getImageData(x-window.mapArt.camera,y,1,1).data];
   }),step);
   assert.deepEqual(point,[[133,255,223,255],[133,255,223,255]]);
   await map.locator('main').screenshot({path:work+'/old-line-map.png'});
   preview={node:step.node,x:step.x,y:step.y,point,objectiveNote:note};
   await map.close();
   await page.bringToFront();
   await page.locator('#atlasClose').click();
   await page.waitForFunction(()=>!document.querySelector('#worldAtlas').open);
   await page.locator('#game').click();
   await drive.walk(step.x);
   await page.keyboard.press('KeyG');
  }
  await drive.count(id,i+1);
 }
 await drive.cross('sne-wp-106204');
 await drive.cross(quest.hub);
 const total=()=>page.evaluate(()=>({xp:window.lab.frame.progression.questXp,mora:window.lab.frame.mora}));
 const before=await total();
 await drive.report(id);
 const after=await total();
 assert.deepEqual([after.xp-before.xp,after.mora-before.mora],[quest.xp,quest.mora]);
 await page.locator('#saveProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('冒険を保存しました'));
 await page.locator('#loadProgress').click();
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('保存した進行で町から再開'));
 await drive.waitNode(quest.hub);
 const saved=await page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
 assert.equal(saved.story.quests[id].status,'complete');
 assert.deepEqual(saved.endgame.bosses[boss],initial.endgame.bosses[boss]);
 assert.deepEqual(errors,[]);
 await fs.writeFile(work+'/old-line-browser.json',JSON.stringify({
  sourceSha256:createHash('sha256').update(input).digest('hex'),quest:id,level:initial.progression.level,
  route:drive.journeys,scenery,preview,reward:[quest.xp,quest.mora],savedReport:true,savedBossClear:true,errors,
 },null,2)+'\n');
 console.log('Lv153: five industrial-line objectives, atlas marker, reward and restored boss clear matched.');
}finally{await browser.close()}
