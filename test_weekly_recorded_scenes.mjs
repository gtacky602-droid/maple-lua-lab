import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {compareOpeningPixels} from './tools/browser_opening_pixels.mjs';
import {waypointDriver,holdPortalFrame} from './tools/browser_waypoint_test.mjs';

const read=async file=>JSON.parse(await fs.readFile(file,'utf8'));
const stygianMode=process.argv[2]==='--stygian';
const work=stygianMode?'work/stygian-recorded-scenes':'work/weekly-recorded-scenes';
const base=process.env.LAB_URL||'http://127.0.0.1:8769/';
const graph=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const openings=stygianMode?(await read('content/stygian-matches.json')).matches:await read('evidence/weekly-opening-poses-lua.json');
const stygianOpenings=stygianMode?await read('content/stygian-openings.json'):{};
const index=await read(stygianMode?'content/stygian-recorded-scenes.json':'content/weekly-recorded-scenes.json');
const weekly=await read('content/weekly-boss-spawns.json');
const innerByArena=new Map(weekly.weeklyBosses.filter(boss=>boss.innerNode).map(boss=>[boss.node,boss.innerNode]));
const innerOpeningCounts=new Map(weekly.weeklyBosses.filter(boss=>boss.rift?.shadowArt)
 .map(boss=>[boss.innerNode,boss.rift.pointsU.length]));
const profiles=['legacy','h48c32','h32c16'];
const available=Object.keys(openings).filter(name=>Object.hasOwn(index,openings[name].node));
const selection=process.argv.slice(stygianMode?3:2);
assert.ok(selection.every(name=>available.includes(name)),'Unknown recorded encounter');
const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
const report={};

function waitRecordedScene(view,id,key=''){
 return view.waitForFunction(([id,key])=>{
  const a=window.mapArt;
  return a?.ready&&a.node===id&&a.weeklyScene===key&&a.backgroundState==='ready'&&(key?a.recordedScene===key:!a.recordedScene);
 },[id,key]);
}

async function verifyRecordedArena(view,id,name,approach){
 const transfers=[];
 const collectTransfer=response=>{
  if(response.url().endsWith('/'+index[id].file))transfers.push(response);
 };
 view.on('response',collectTransfer);
 const waitScene=key=>waitRecordedScene(view,id,key);
 await waitScene('');
 const opening=await view.evaluate(()=>({placements:window.mapArt.placements,camera:window.mapArt.camera}));
 const travelerMarkers=view.locator('.recorded-traveler:visible');
 assert.equal(opening.placements.length,stygianOpenings[id]?.parts.length??innerOpeningCounts.get(id)??1);
 if(stygianMode)assert.ok(await view.locator('#stygianPoses').isVisible());
 assert.ok(await view.locator('#camera').isEnabled());
 assert.equal(transfers.length,0);
 await view.uncheck('#decodedBackground');
 await view.uncheck('#matchSpritePng');
 const stages={};
 const selections=Object.entries(index[id].views).sort(([,a],[,b])=>a.order-b.order);
 for(const [key,entry] of selections){
  await view.selectOption('#weeklyScene',key);
  await waitScene(key);
  assert.ok(await view.locator('#fidelityControls').isHidden());
  if(stygianMode){
   assert.ok(await view.locator('#stygianPoses').isHidden());
   assert.ok((await view.locator('#status').innerText()).includes(index[id].difficulty));
  }
  assert.ok(await view.locator('#camera').isDisabled());
  assert.equal(await view.evaluate(()=>window.mapArt.camera),entry.camera);
  const traveler=entry.traveler;
  const markers=await travelerMarkers.evaluateAll(elements=>elements.map(marker=>({
   x:Number.parseFloat(marker.style.left)*9.6,y:Number.parseFloat(marker.style.top)*5.4,text:marker.textContent
  })));
  assert.equal(markers.length,traveler?2:0);
  for(const marker of markers){
   assert.ok(Math.abs(marker.x-(traveler.x-entry.camera))<.01);
   assert.ok(Math.abs(marker.y-traveler.y)<.01);
   assert.equal(marker.text,traveler.damage===undefined?'旅人':`旅人・被ダメージ ${traveler.damage}`);
  }
  if(traveler)assert.match(await view.locator('#recordedTravelerSummary').innerText(),/^旅人/);
  const frame=await read(work+'/'+id+'/'+key+'.json');
  const stage={...nodes[id],platforms:frame.platforms};
  const comparison={};
  for(const profile of profiles){
   await view.selectOption('#profile',profile);
   await view.waitForFunction(profile=>window.mapArt?.ready&&window.mapArt.profile===profile,profile);
   const pixels=await compareOpeningPixels(view,frame.png,frame[profile],stage,entry.camera);
   assert.deepEqual(pixels,{png:0,rect:0},id+' '+key+' '+profile);
   const rectangles=frame[profile].filter(d=>d.kind==='rect').length;
   const cost=await view.locator('#viewportCost').innerText();
   if(frame.legacy.some(draw=>draw.kind==='rect')){
    assert.ok(cost.includes('矩形 '+rectangles.toLocaleString('ja-JP')+'個'));
   }else{
    assert.equal(rectangles,0);
    assert.equal(cost,'この画角に表示する素材はありません');
   }
   comparison[profile]={rectangles,differentPixels:pixels};
  }
  await view.locator('main').screenshot({path:work+'/'+id+'/'+key+'.png'});
  stages[key]={label:entry.label,move:entry.move,moveTick:entry.moveTick,camera:entry.camera,comparison,...(traveler&&{traveler})};
 }
 view.off('response',collectTransfer);
 assert.equal(transfers.length,1);
 const transfer=transfers[0];
 assert.ok(transfer.url().endsWith(index[id].file));
 const headers=transfer.headers();
 const transferBytes=Number(headers['content-length']);
 if(process.env.LAB_RECORDING_EXPECT_GZIP){
  assert.equal(headers['content-encoding'],'gzip');
  assert.ok(transferBytes<(await fs.stat(index[id].file)).size*.25);
 }
 await view.selectOption('#weeklyScene','');
 await waitScene('');
 assert.ok(await view.locator('#camera').isEnabled());
 if(stygianMode)assert.ok(await view.locator('#stygianPoses').isVisible());
 assert.equal(await travelerMarkers.count(),0);
 assert.ok(await view.locator('#recordedTravelerSummary').isHidden());
 assert.deepEqual(await view.evaluate(()=>({placements:window.mapArt.placements,camera:window.mapArt.camera})),opening);
 const key=(selections.find(([,frame])=>frame.camera!==0||frame.traveler)??selections.at(-1))[0];
 await view.setViewportSize({width:390,height:844});
 const mobile=await view.evaluate(()=>{
  const [a,b]=['png','rect'].map(id=>document.getElementById(id).getBoundingClientRect());
  return a.width===b.width&&a.x===b.x&&b.y>=a.bottom&&b.right<=innerWidth;
 });
 assert.ok(mobile);
 const directUrl=new URL(view.url());
 directUrl.searchParams.set('weeklyScene',key);
 directUrl.searchParams.set('camera','0');
 await view.goto(directUrl.href);
 await waitScene(key);
 assert.equal(await view.evaluate(()=>window.mapArt.camera),index[id].views[key].camera);
 if(index[id].views[key].traveler)assert.equal(await travelerMarkers.count(),2);
 await view.selectOption('#weeklyScene','');
 await waitScene('');
 assert.deepEqual(await view.evaluate(()=>window.mapArt.placements),opening.placements);
 console.log(id,Object.keys(stages).length,'recordings matched');
 return {name,cameraLockedToRecording:true,approach,stages,narrowViewport:mobile,returnedToOpening:true,restoredDirectLink:true,
  transfer:{encoding:headers['content-encoding']??'identity',bytes:transferBytes,loadsDuringComparison:1}};
}

try{
 for(const name of selection.length?selection:available){
  const entrance=openings[name],id=entrance.node;
  const page=await browser.newPage({viewport:{width:1420,height:970}});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto(base);
  let approach=entrance.approach;
  if(stygianMode){
   await page.getByRole('button',{name:'本編ルートへ',exact:true}).click();
   await page.waitForFunction(()=>window.lab?.frame.story.active);
   await page.keyboard.press('KeyM');
   await page.locator('#atlasWorld').evaluate(button=>{if(!button.disabled)button.click()});
   await page.waitForFunction(()=>window.lab.frame.worldMap?.region==='world');
   await page.selectOption('#atlasLayer','boss');
   await page.waitForFunction(()=>window.lab.frame.worldMap?.layer==='boss');
   await page.selectOption('#atlasField',id);
   approach=['world','boss',id];
  }else{
   const drive=waypointDriver(page,nodes,{walkTimeout:30000});
   await page.locator('#importSave').setInputFiles('work/weekly-opening/'+name+'-save.json');
   await drive.waitNode(entrance.hub);
   const [waypoint,...trail]=approach;
   if(waypoint!==entrance.hub)await drive.warp(waypoint);
   for(const stop of trail)await drive.cross(stop);
   await holdPortalFrame(page);
   await drive.cross(id);
   await page.locator('#game').click();
   await page.keyboard.press('KeyM');
  }
  const link=page.locator((stygianMode?'#atlasBossPoses':'#atlasBackgroundCompare')+'[href*="'+id+'"]');
  const [view]=await Promise.all([page.waitForEvent('popup'),link.click()]);
  view.on('pageerror',error=>errors.push(error.message));
  report[id]=await verifyRecordedArena(view,id,name,approach);
  const inner=innerByArena.get(id);
  if(inner&&index[inner]){
   const guide=view.locator('#battleTransferGuide a');
   await guide.click();
   await waitRecordedScene(view,inner);
   await view.setViewportSize({width:1420,height:970});
   report[inner]=await verifyRecordedArena(view,inner,name,[id,inner]);
   await guide.click();
   await waitRecordedScene(view,id);
   report[inner].visitedFrom=id;
   report[inner].linkedBackTo=id;
  }
  assert.deepEqual(errors,[]);
  await view.close();
  await page.close();
 }
 await fs.writeFile(work+'/browser.json',JSON.stringify(report,null,2)+'\n');
}finally{await browser.close()}
