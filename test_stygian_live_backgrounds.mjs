import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {backgroundAt,instrumentSceneryDraws,tierValues,waitForDraw} from './tools/browser_scenery_draws.mjs';
import {holdPortalFrame,waypointDriver} from './tools/browser_waypoint_test.mjs';

const read=async path=>JSON.parse(await fs.readFile(path,'utf8'));
const base=process.env.LAB_URL||'http://127.0.0.1:9117/';
const output=process.env.LAB_STYGIAN_BACKGROUNDS_OUTPUT||'work/stygian-live-backgrounds';
const savePath='evidence/stygian-tier-expedition-save.json';
const saveBytes=await fs.readFile(savePath);
const savedRecords=JSON.parse(saveBytes).endgame.stygian;
assert.equal(Object.keys(savedRecords).length,28);
const {matches}=await read('content/stygian-matches.json');
const {verified}=await read('evidence/stygian-openings-browser.json');
const graph=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const tiers=[0,...tierValues];
const results={};
const errors=[];
await fs.mkdir(output,{recursive:true});

const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
try{
 const context=await browser.newContext({viewport:{width:1360,height:940}});
 context.on('page',page=>page.on('pageerror',e=>errors.push(e.message)));
 await instrumentSceneryDraws(context);
 const page=await context.newPage();
 const drive=waypointDriver(page,nodes,{walkTimeout:25000});
 const tierPicker=page.locator('#playBackgroundTier');
 const modePicker=page.locator('#stygianMode');
 const start=page.locator('#stygianStart');
 const exit=page.locator('#endgameRun [data-action="endgame_exit"]');
 const records=()=>page.evaluate(()=>window.lab.frame.endgame.stygian);
 await page.goto(base);
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles(savePath);
 await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
 assert.deepEqual(await records(),savedRecords);

 async function openMapComparison(id,source,tier){
  await page.evaluate(()=>document.activeElement.blur());
  await page.keyboard.press('KeyM');
  await page.waitForFunction(id=>window.lab.frame.worldMap?.selected?.id===id,id);
  const link=page.locator('#atlasBossPoses');
  await link.waitFor();
  const href=new URL(await link.getAttribute('href'),base);
  assert.equal(href.searchParams.get('node'),id);
  assert.equal(href.hash,'#stygianPoses');
  if(tier)assert.equal(href.searchParams.get('tier'),String(tier));
  else assert.equal(href.searchParams.get('background'),'original');
  const [viewer]=await Promise.all([page.waitForEvent('popup'),link.click()]);
  await viewer.waitForFunction(({id,tier})=>window.mapArt?.node===id&&window.mapArt.ready&&
    window.mapArt.backgroundState==='ready'&&(window.mapArt.decodedBackgroundRectangles??0)===tier,{id,tier});
  const state=await viewer.evaluate(()=>window.mapArt);
  assert.equal(state.backgroundFile,source);
  assert.equal(state.backgroundFallback,false);
  assert.ok(await viewer.locator('#stygianPoses').evaluate(panel=>panel.open&&!panel.hidden));
  await waitForDraw(viewer,'png',backgroundAt(source,0));
  await Promise.all(['rect','duelPng','duel32','duel16'].map(canvas=>waitForDraw(viewer,canvas,backgroundAt(source,tier))));
  if(tier===4096){
   await viewer.locator('#rect').screenshot({path:output+'/'+id+'-map-4096.png'});
  }
  const seen=await viewer.evaluate(()=>window.sceneryDraws.rect);
  await viewer.close();
  await page.bringToFront();
  await page.keyboard.press('KeyM');
  await page.locator('#worldAtlas').waitFor({state:'hidden'});
  return seen;
 }

 for(const [match,spec] of Object.entries(matches)){
  const id=spec.node,source=verified[id].source;
  if(await drive.node()!==spec.hub)await drive.warp(spec.hub);
  await drive.cross(id);
  const draws={},mapDraws={};
  const launchModes=[];
  for(const mode of spec.modes){
   await modePicker.selectOption(mode.id);
   await page.locator('#stygianSet').selectOption('troupe');
   assert.equal(await start.isEnabled(),true,match+' '+mode.id);
   const resume=await holdPortalFrame(page,'stygian_start:'+match+':'+mode.id+':troupe');
   try{
    await start.click();
    await page.waitForFunction(({id,match,mode})=>{
     const f=window.lab.frame;
     return f.story.node===id&&f.endgameRun?.match===match&&f.endgameRun.mode===mode&&f.endgameRun.status==='fighting';
    },{id,match,mode:mode.name});
    const hp=await page.evaluate(()=>window.lab.frame.boss.maxhp);
    assert.equal(hp,mode.hp,match+' '+mode.id);
    await page.waitForFunction(hp=>document.querySelector('#stygianHp').max===hp,hp);
    launchModes.push({id:mode.id,name:mode.name,hp});

    for(const tier of tiers){
     await tierPicker.selectOption(String(tier));
     const expected=backgroundAt(source,tier);
     await waitForDraw(page,'game',expected);
     const draw=await page.evaluate(()=>window.sceneryDraws.game);
     if(mode.id==='normal'){
      draws[tier]=draw;
      if(tier===0||tier===4096){
       await page.locator('#game').screenshot({path:output+'/'+id+'-game-'+tier+'.png'});
       mapDraws[tier]=await openMapComparison(id,source,tier);
       assert.deepEqual(mapDraws[tier],draw);
      }
     }else assert.deepEqual(draw,draws[tier],match+' '+mode.id+' '+tier);
    }
    await exit.click();
    await page.waitForFunction(id=>!window.lab.frame.endgameRun&&window.lab.frame.stygianDesk&&
      window.lab.frame.story.node===id,id);
   }finally{
    await resume();
   }
  }
  assert.deepEqual(await records(),savedRecords);
  results[id]={match,name:spec.name,source,entry:drive.journeys.at(-1),launchModes,draws,mapDraws};
  console.log(id+' '+launchModes.length+' launches × '+tiers.length+' backgrounds');
 }

 assert.deepEqual(errors,[]);
 assert.deepEqual(await fs.readFile(savePath),saveBytes);
 const difficultyStarts=Object.values(results).reduce((count,row)=>count+row.launchModes.length,0);
 const report={save:{path:savePath,sha256:createHash('sha256').update(saveBytes).digest('hex'),
  earnedRecordsPreserved:Object.keys(savedRecords).length},openingTicksHeld:true,
  difficultyStarts,liveDraws:difficultyStarts*tiers.length,mapVisits:Object.keys(results).length*2,
  arenas:results};
 await fs.writeFile(output+'/stygian-live-backgrounds-browser.json',JSON.stringify(report,null,2)+'\n');
}finally{
 await browser.close();
}
