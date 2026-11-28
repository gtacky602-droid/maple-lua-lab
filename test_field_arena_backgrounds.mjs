import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {holdPortalFrame,waypointDriver} from './tools/browser_waypoint_test.mjs';

const read=async path=>JSON.parse(await fs.readFile(path,'utf8'));
const tierValues=[4096,4608,5120,5632,6144];
const base=process.env.LAB_URL||'http://127.0.0.1:9117/';
const output=process.env.LAB_FIELD_BACKGROUNDS_OUTPUT||'work/field-arena-backgrounds';
const mode=process.env.LAB_FIELD_BACKGROUNDS_TEST||'all';
assert.ok(['map','play','all'].includes(mode));
const roster=(await read('content/field-boss-spawns.json')).fieldBosses;
const weekly=(await read('content/weekly-boss-spawns.json')).weeklyBosses;
const graph=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const routeSuspended=id=>Object.hasOwn(graph.suspendedRegions??{},nodes[id].region);
const rosterNodes=bosses=>[...new Set(bosses.flatMap(b=>[b.node,b.innerNode]).filter(Boolean))].sort();
const fieldIds=rosterNodes(roster);
const sourceByNode=new Map();
for(const file of (await fs.readdir('assets')).filter(n=>n.endsWith('-background-generation.json'))){
 for(const row of (await read('assets/'+file)).scenes??[]){
  if(row.phase)continue;
  for(const id of [row.node,...(row.sharedNodes??[])]){
   if(!fieldIds.includes(id))continue;
   assert.ok(!sourceByNode.has(id),'Duplicate default background for '+id);
   sourceByNode.set(id,row.source);
  }
 }
}
assert.deepEqual([...sourceByNode.keys()].sort(),fieldIds);
const costs=(await read('evidence/scenery-download-tiers.json')).fileBytesByRectangles;
const sourceFiles=new Set(sourceByNode.values());
const pixelsBySource=new Map();
for(const file of (await fs.readdir('evidence')).filter(n=>n.endsWith('-background-compression.json'))){
 for(const [source,scene] of Object.entries((await read('evidence/'+file)).scenes??{})){
  if(!sourceFiles.has(source))continue;
  const hashes=Object.fromEntries(scene.tiers.map(row=>[row.rectangles,row.rgbSha256]));
  if(pixelsBySource.has(source))assert.deepEqual(pixelsBySource.get(source),hashes,source);
  pixelsBySource.set(source,hashes);
 }
}
for(const source of sourceFiles){
 assert.ok(pixelsBySource.has(source)&&costs[source],source);
 assert.deepEqual(Object.keys(pixelsBySource.get(source)).map(Number),tierValues);
 assert.deepEqual(Object.keys(costs[source]).map(Number),tierValues);
}

const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
const errors=[];
const pixelCache=new Map();
await fs.mkdir(output,{recursive:true});

function backgroundAt(source,tier){
 const stem=source.replace(/-background-v1\.png$/,'');
 if(!tier||tier===6144)return {file:tier?stem+'-native-preview-v1.png':source,crop:null};
 const index=tierValues.indexOf(tier);
 assert.ok(index>=0);
 return {file:stem+'-native-tiers-v1.webp',crop:[512*(index%2),288*Math.floor(index/2),512,288]};
}

async function instrument(page){
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>{
  const original=CanvasRenderingContext2D.prototype.drawImage;
  window.sceneryDraws={};
  CanvasRenderingContext2D.prototype.drawImage=function(image,...args){
   original.call(this,image,...args);
   const id=this.canvas.id;
   if(['game','png','rect'].includes(id)&&image.src&&args.at(-2)===1160&&args.at(-1)===540){
    window.sceneryDraws[id]={file:new URL(image.src).pathname.split('/').pop(),crop:args.length===8?args.slice(0,4):null};
   }
  };
 });
}

async function waitForDraw(page,canvas,expected){
 await page.waitForFunction(({canvas,expected})=>{
  const draw=window.sceneryDraws[canvas];
  return draw?.file===expected.file&&JSON.stringify(draw.crop)===JSON.stringify(expected.crop);
 },{canvas,expected});
}

async function pixelHash(page,expected){
 const key=JSON.stringify(expected);
 if(!pixelCache.has(key)){
  pixelCache.set(key,await page.evaluate(async ({file,crop})=>{
   const image=new Image();image.src='assets/'+file;
   await image.decode();
   const c=document.createElement('canvas');c.width=512;c.height=288;
   const ctx=c.getContext('2d');
   ctx.drawImage(image,...(crop??[0,0,512,288]),0,0,512,288);
   const rgb=ctx.getImageData(0,0,512,288).data.filter((_,i)=>i%4!==3);
   return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',rgb)),n=>n.toString(16).padStart(2,'0')).join('');
  },expected));
 }
 return pixelCache.get(key);
}

async function checkMap(){
 const page=await browser.newPage({viewport:{width:1280,height:900}});
 await instrument(page);
 const entry='ruin-serpent-field-pit';
 await page.goto(base);
 await page.getByRole('button',{name:'本編ルートへ',exact:true}).click();
 await page.waitForFunction(()=>window.lab?.frame.story.active);
 await page.keyboard.press('KeyM');
 await page.locator('#atlasWorld').click();
 await page.locator('#atlasLayer').selectOption('boss');
 await page.locator('#atlasField').selectOption(entry);
 const launch=page.locator('#atlasBackgroundCompare[href*="'+entry+'"]');
 const [popup]=await Promise.all([page.waitForEvent('popup'),launch.click()]);
 await popup.waitForFunction(id=>window.mapArt?.node===id&&window.mapArt.backgroundState==='ready',entry);
 await popup.close();
 await page.goto(base+'map-art.html?arena=field&measured=1&placements=live&tier=4096&compare=background&node='+entry);
 await page.waitForFunction(()=>window.mapArt?.ready&&window.mapArt.backgroundState==='ready');
 const listed=()=>page.locator('#nodeSearchResults button[data-node]').evaluateAll(all=>all.map(b=>b.dataset.node).sort());
 assert.deepEqual(await listed(),fieldIds);
 assert.equal(await page.locator('#mapNodePicker').evaluate(el=>el.open),true);
 for(const [filter,records] of [['normal',roster.filter(b=>!b.id.startsWith('legend-'))],
    ['legend',roster.filter(b=>b.id.startsWith('legend-'))],['weekly',weekly]]){
  await page.selectOption('#nodeArenaFilter',filter);
  assert.deepEqual(await listed(),rosterNodes(records),filter);
 }
 const sample=weekly.find(b=>b.innerNode);
 await page.locator('#nodeSearch').fill(sample.name);
 assert.ok((await listed()).includes(sample.innerNode));
 await page.locator('#clearNodeSearch').click();
 assert.equal(await page.locator('#nodeArenaFilter').inputValue(),'');
 await page.selectOption('#nodeArenaFilter','field');
 await page.check('#nodeMeasuredFilter');

 const sceneResults={};
 for(const id of fieldIds){
  const button=page.locator('#nodeSearchResults [data-node="'+id+'"]');
  const suspended=routeSuspended(id);
  assert.equal((await button.innerText()).includes('本編ルート休止中'),suspended,id);
  await button.click();
  await page.waitForFunction(id=>window.mapArt?.node===id&&window.mapArt.backgroundState==='ready',id);
  const source=sourceByNode.get(id);
  assert.deepEqual(await page.evaluate(()=>[window.mapArt.backgroundFile,window.mapArt.routeSuspended]),[source,suspended],id);
  assert.equal((await page.locator('#status').innerText()).includes('本編ルート休止中'),suspended,id);
  await waitForDraw(page,'png',backgroundAt(source,0));
  const tiers={};
  for(const n of tierValues){
   await page.selectOption('#backgroundTier',String(n));
   await page.waitForFunction(n=>window.mapArt?.decodedBackgroundRectangles===n,n);
   const expected=backgroundAt(source,n);
   assert.equal(await page.evaluate(()=>window.mapArt.decodedBackgroundFile),expected.file,id);
   await waitForDraw(page,'rect',expected);
   const pixel=await pixelHash(page,expected);
   assert.equal(pixel,pixelsBySource.get(source)[n],id+' / '+n);
   const filename=source.replace('-background-v1.png','-'+n+'.lua');
   const link=page.locator('#sceneryDownload[download="'+filename+'"]');
   await link.waitFor();
   const bytes=await link.evaluate(async a=>(await (await fetch(a.href)).blob()).size);
   assert.equal(bytes,costs[source][n],id+' / '+n);
   tiers[n]={bytes,pixelHash:pixel};
  }
  if(suspended){
   await page.selectOption('#backgroundTier','4096');
   await waitForDraw(page,'rect',backgroundAt(source,4096));
   await page.locator('main').screenshot({path:output+'/'+id+'-background.png'});
  }
  sceneResults[id]={source,routeSuspended:suspended,tiers};
  if(Object.keys(sceneResults).length%20===0)console.log(Object.keys(sceneResults).length+' arena backgrounds checked.');
 }
 await page.close();
 const roomsBySource=Map.groupBy(fieldIds,id=>sourceByNode.get(id));
 const sharedLocations=Object.fromEntries([...roomsBySource].filter(([,ids])=>ids.length>1));
 return {fieldPickerCount:fieldIds.length,atlasEntry:entry,uniqueSources:sourceFiles.size,sharedLocations,
  suspendedRooms:fieldIds.filter(routeSuspended),
  sceneCount:fieldIds.length,verifiedTiers:fieldIds.length*tierValues.length,scenes:sceneResults};
}

const routes={
 'sumeru-jadeplume-grove':['sumeru-field'],
 'suanni-field-sanctum':['chenyu-depth'],
 'nod-quiet-rim':['nod-field','nod-special-camp','nod-reflector-shore','nod-reflection-garden'],
 'novo-ice-vault':['snezhnaya-field','novokichev-camp','novo-frozen-works','novo-drift-passage'],
 'chenyu-boulder-gully':['chenyu-camp','chenyu-tea-terraces','chenyu-cart-road','chenyu-tea-pavilion'],
 'enkan-tablet-hollow':['enkanomiya-camp','enkan-route-gallery'],
 'bygone-bell-archive':['bygone-camp','bygone-listening-gallery']
};

async function checkPlay(){
 const results={};
 const chosen=process.env.LAB_FIELD_BACKGROUND_ROOMS?.split(',')??Object.keys(routes);
 for(const id of chosen){
  const page=await browser.newPage({viewport:{width:1200,height:920}});
  await instrument(page);
  const drive=waypointDriver(page,nodes,{walkTimeout:25000});
  await page.goto(base);
  await page.waitForFunction(()=>window.lab?.frame);
  await page.locator('#importSave').setInputFiles('evidence/remaining-survey-save.json');
  await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
  const [waypoint,...trail]=routes[id];
  console.log(id+' via '+waypoint);
  if(await drive.node()!==waypoint)await drive.warp(waypoint);
  if(routeSuspended(id)){
   const gate=nodes[waypoint].exits.find(e=>e.to===trail[0]);
   assert.ok(gate&&routeSuspended(gate.to),id);
   await drive.walk(gate.x);
   const exposed=await page.evaluate(([arena,gate])=>{
    const f=window.lab.frame;
    return {node:f.story.node,gate:f.storyPortals?.some(p=>p.to===gate)??false,
     listed:f.storyGraph.nodes.some(node=>node.id===arena)};
   },[id,gate.to]);
   assert.deepEqual(exposed,{node:waypoint,gate:false,listed:false});
   results[id]={source:sourceByNode.get(id),routeSuspended:true,checkedFrom:waypoint};
   await page.close();
   console.log(id+' remains outside the playable routes; its background is checked in the comparison.');
   continue;
  }
  for(const through of trail)await drive.cross(through);
  await holdPortalFrame(page);
  await drive.cross(id);
  const source=sourceByNode.get(id);
  const tier=page.locator('#playBackgroundTier');
  const drawResults={};
  for(const n of [0,...tierValues]){
   await tier.selectOption(String(n));
   await waitForDraw(page,'game',backgroundAt(source,n));
   drawResults[n]=await page.evaluate(()=>window.sceneryDraws.game);
  }
  await tier.selectOption('4096');
  await waitForDraw(page,'game',backgroundAt(source,4096));
  const link=page.locator('#currentStageComparison[href*="tier=4096"]');
  const [view]=await Promise.all([page.waitForEvent('popup'),link.click()]);
  await view.waitForFunction(id=>window.mapArt?.node===id&&window.mapArt.backgroundState==='ready'&&
    window.mapArt.decodedBackgroundRectangles===4096,id);
  assert.equal(await view.evaluate(()=>window.mapArt.backgroundFile),source);
  assert.equal(await view.evaluate(()=>window.mapArt.decodedBackgroundFile),drawResults[4096].file);
  await view.locator('main').screenshot({path:output+'/'+id+'-background.png'});
  await view.close();
  await page.close();
  results[id]={source,journeys:drive.journeys,draws:drawResults};
  console.log(id+' gameplay and comparison');
 }
 return results;
}

try{
 if(mode!=='play'){
  const result=await checkMap();
  assert.deepEqual(errors,[]);
  await fs.writeFile(output+'/field-arena-backgrounds-browser.json',JSON.stringify(result,null,2)+'\n');
 }
 if(mode!=='map'){
  const result=await checkPlay();
  assert.deepEqual(errors,[]);
  await fs.writeFile(output+'/field-arena-gameplay-backgrounds.json',JSON.stringify(result,null,2)+'\n');
 }
}finally{
 await browser.close();
}
