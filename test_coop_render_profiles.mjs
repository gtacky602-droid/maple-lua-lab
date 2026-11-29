import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [output]=process.argv.slice(2);
const options={
 sprite:{mode:'sprite',label:'元PNG'},
 rect:{mode:'rect',label:'標準矩形'},
 rectReuse:{mode:'rect',label:'標準矩形・再利用',reuse:true},
 light:{mode:'h32c16',label:'軽量16色'},
 lightReuse:{mode:'h32c16',label:'軽量16色・再利用',reuse:true},
 palette:{mode:'h32c16',label:'軽量16色・原寸合成',palette:true},
};
const forward=Object.keys(options);
const order=[...forward,...[...forward].reverse()];
const {nodes}=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const graph=Object.fromEntries(nodes.map(node=>[node.id,node]));
const frame=page=>page.evaluate(()=>window.lab.frame);
const browser=await chromium.launch({channel:'chrome',headless:true,
 args:['--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows']});
const errors=[];
const field='mond-road';
const companions=['amber','ayaka','beidou','wanderer'];

async function start(companion){
 const context=await browser.newContext({viewport:{width:1180,height:880}});
 const page=await context.newPage();
 page.on('pageerror',error=>errors.push(error.message));
 await page.goto(process.env.LAB_URL);
 await page.waitForFunction(()=>window.lab?.frame);
 const {session}=await frame(page);
 await page.locator('#importSave').setInputFiles(join(output,'campaign.json'));
 await page.waitForFunction(old=>window.lab.frame.session!==old,session);
 const drive=waypointDriver(page,graph,{walkTimeout:20000});
 if(await drive.node()!=='mond-town')await drive.warp('mond-town');
 await page.locator(`[data-action="companion:${companion}"]`).click();
 await page.waitForFunction(id=>window.lab.frame.companion?.id===id,companion);
 await page.locator('#allyFire').click();
 await page.waitForFunction(()=>window.lab.frame.holdAllyFire);
 await drive.cross(field);
 await page.locator('#coopPanel summary').click();
 console.log(companion,'ready in',field);
 return {page,drive};
}

async function setProfile(page,profile){
 const {mode,palette,reuse}=options[profile];
 await page.locator('#renderMode').selectOption(mode);
 if(mode!=='sprite'){
  await page.locator('#livePalettePixels').setChecked(Boolean(palette));
  await page.locator('#reuseRectBatches').setChecked(Boolean(reuse));
 }
 await page.locator('#frameTransferSize').waitFor({state:'visible'});
 assert.match(await page.locator('#frameTransferSize').textContent(),/フレーム応答.*B/);
}

async function measureMove(players,key,sign){
 await Promise.all(players.map(({page})=>page.evaluate(({key,sign})=>{
  document.activeElement.blur();
  window.sampleMove=null;
  const listen=event=>{
   if(event.code!==key)return;
   window.removeEventListener('keydown',listen,true);
   const active=()=>window.lab.frame.actors.find(actor=>actor.id===window.lab.frame.active);
   const initial=active().x, start=performance.now();
   const observe=()=>{
    if((active().x-initial)*sign>=1){
     window.sampleMove=performance.now()-start;
    }else if(performance.now()-start<8000)requestAnimationFrame(observe);
   };
   requestAnimationFrame(observe);
  };
  window.addEventListener('keydown',listen,true);
 },{key,sign})));
 await Promise.all(players.map(({page})=>page.keyboard.down(key)));
 try{
  const values=await Promise.all(players.map(async ({page})=>{
   const handle=await page.waitForFunction(()=>window.sampleMove!==null&&{ms:window.sampleMove},null,{timeout:8500});
   const {ms}=await handle.jsonValue();
   await handle.dispose();
   return ms;
  }));
  await delay(125);
  return values;
 }finally{
  await Promise.all(players.map(({page})=>page.keyboard.up(key)));
 }
}

function distribution(values){
 const sorted=[...values].sort((a,b)=>a-b);
 assert.ok(sorted.length);
 const at=p=>Math.round(sorted[Math.ceil(sorted.length*p)-1]*10)/10;
 return {p50:at(.5),p95:at(.95),samples:sorted.length};
}

async function measureProfiles(players){
 const runs=[];
 for(const profile of order){
  await Promise.all(players.map(({page})=>setProfile(page,profile)));
  await delay(450);
  if(options[profile].reuse){
   const page=players[0].page;
   const response=await page.waitForResponse(res=>res.url().endsWith('/api/frame')&&
    res.request().postDataJSON()?.rectBatchCache?.known.length>0);
   assert.ok((await response.json()).rectBatches.some(batch=>batch===null));
  }
  await Promise.all(players.map(({page})=>page.evaluate(()=>{
   window.beginRenderSample=window.lab.records.at(-1);
  })));
  const packets=[],latencies=[];
  const observe=response=>{
   if(!response.url().endsWith('/api/frame')||!response.ok())return;
   const {profile:mode,restore,checkpoint,rectBatchCache}=response.request().postDataJSON();
   if(mode!==options[profile].mode||restore||checkpoint||
    Boolean(rectBatchCache)!==Boolean(options[profile].reuse))return;
   const bytes=Number(response.headers()['content-length']);
   assert.ok(bytes>0);
   packets.push({bytes,encoding:response.headers()['content-encoding']??'identity'});
  };
  for(const {page} of players)page.on('response',observe);
  try{
   for(const direction of [1,-1,1,-1,1,-1]){
    latencies.push(...await measureMove(players,direction>0?'KeyD':'KeyA',direction));
    await delay(140);
   }
  }finally{
   for(const {page} of players)page.off('response',observe);
  }
  const records=(await Promise.all(players.map(({page})=>page.evaluate(()=>{
   const rows=window.lab.records;
   const start=rows.indexOf(window.beginRenderSample);
   if(start<0)throw Error('Render sample start was dropped');
   return rows.slice(start+1);
  })))).flat();
  assert.ok(packets.length>40&&records.length>40);
  assert.ok(Math.abs(packets.length-records.length)<=16,
   `Different sampling windows for ${profile}: ${packets.length} receipts, ${records.length} draws`);
  assert.equal(latencies.length,24);
  runs.push({profile,packets,latencies,records});
  console.log(profile,packets.length,'frames; input p50',distribution(latencies).p50,'ms');
 }
 return Object.fromEntries(Object.keys(options).map(profile=>{
  const selected=runs.filter(run=>run.profile===profile);
  const packets=selected.flatMap(run=>run.packets), records=selected.flatMap(run=>run.records);
  return [profile,{
   inputToCanvasMs:distribution(selected.flatMap(run=>run.latencies)),
   responseBodyBytes:distribution(packets.map(packet=>packet.bytes)),
   canvasJsMs:distribution(records.map(record=>record.render_ms)),
   canvasCalls:distribution(records.map(record=>record.calls)),
   luaAndFrameMs:distribution(records.map(record=>record.lua_ms)),
   visibleEnemies:distribution(records.map(record=>record.visible)),
   gzipResponses:packets.filter(packet=>packet.encoding==='gzip').length,
   runInputMedians: selected.map(run=>distribution(run.latencies).p50),
  }];
 }));
}

async function snapshot(page){
 const routePattern='**/api/frame';
 const snapshot=await new Promise((resolve,reject)=>{
  page.route(routePattern,async route=>{
   try{
    const body=route.request().postDataJSON();
    const response=await route.fetch({postData:{...body,render:'rect',profile:'h32c16',packRectArt:true,rectBatchCache:{},
     compare:true,profiles:['png','rect']}});
    const data=await response.json();
    await route.fulfill({response});
    resolve(data);
   }catch(error){reject(error)}
  },{times:1}).catch(reject);
 });
 const {comparisons,rectBatchCache:coldCache,...base}=snapshot;
 assert.ok(comparisons.length===2&&comparisons.every(row=>row.t===base.t));
 assert.ok(base.rectBatches.length&&base.coop.peers.length===3);
 const variants=Object.fromEntries(comparisons.map(row=>[row.profile==='png'?'sprite':'rect',
  {...base,draws:row.draws,commands:row.commands,rectBatches:null}]));
 assert.ok(coldCache.ids.some(Boolean)&&base.rectBatches.every(Array.isArray));
 variants.light={...base,rectBatchCache:coldCache};
 variants.palette=base;
 variants.lightReuse={...base,rectBatchCache:coldCache,
  rectBatches:base.rectBatches.map((batch,i)=>coldCache.ids[i]?null:batch)};
 const images={};
 let held=base;
 const replay=route=>{
  const body=JSON.stringify(held);
  return route.fulfill({body,contentType:'application/json',headers:{'content-length':String(Buffer.byteLength(body))}});
 };
 await page.route(routePattern,replay);
 try{
  for(const [id,sample] of Object.entries(variants)){
   // The test replays one recorded simulation tick through the live Canvas renderer.
   held={...sample,comparisonCapture:id};
   await setProfile(page,id);
   await page.waitForFunction(id=>window.lab.frame.comparisonCapture===id,id);
   const image=await page.locator('#game').evaluate(canvas=>canvas.toDataURL('image/png'));
   const png=Buffer.from(image.split(',')[1],'base64');
   await fs.writeFile(join(output,id+'.png'),png);
   images[id]=image;
  }
 }finally{
  await page.unroute(routePattern,replay);
 }
 assert.equal(images.lightReuse,images.light,'Reusing rectangle batches changed Canvas pixels');
 return {sameSimulationTick:base.coop.tick,images};
}

async function writeComparison(images,profiles,tick){
 const kb=n=>(n/1024).toFixed(1);
 const panels=Object.entries(options).filter(([id])=>images[id]).map(([id,{label}])=>{
  const p=profiles[id];
  return `<figure><figcaption><strong>${label}</strong><span>応答中央値 ${kb(p.responseBodyBytes.p50)} KiB ／ 入力中央値 ${p.inputToCanvasMs.p50} ms</span></figcaption><img src="${images[id]}" alt="${label}で描画した4人の共有狩場"></figure>`;
 }).join('');
 const html=`<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
 <title>南の街道の描画比較</title><style>body{margin:0;background:#13252b;color:#eff4ef;font:16px system-ui,sans-serif}main{margin:auto;padding:24px;max-width:1400px}h1{margin:0;font-size:1.65rem}p{line-height:1.6;color:#c4d6d5}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,450px),1fr));gap:16px}figure{margin:0;background:#1d333b;border:1px solid #516872;border-radius:8px;overflow:hidden}figcaption{padding:8px 12px}span{display:block;color:#c4d6d5;font-size:.88rem}img{width:100%;display:block;image-rendering:pixelated}</style>
 <main><h1>南の街道の描画比較</h1><p>4人・8キャラ・敵16体の共有マップ。同じLuaのフレーム（tick ${tick}）を描画しました。Chromeの4画面で、移動入力からCanvasへの反映と、プレイ中のフレーム応答本文を測りました。画像の初回読み込みは集計対象外です。</p><section>${panels}</section></main></html>`;
 await fs.writeFile(join(output,'comparison.html'),html);
}

try{
 const players=[];
 for(const companion of companions)players.push(await start(companion));
 const [host,...guests]=players;
 await host.page.locator('#coopCreate').click();
 await host.page.waitForFunction(()=>window.lab.frame.coop?.code);
 const {code}=(await frame(host.page)).coop;
 for(const {page} of guests){
  await page.locator('#coopCode').fill(code);
  await page.locator('#coopJoin').click();
  await page.waitForFunction(code=>window.lab.frame.coop.code===code,code);
 }
 for(const [index,{page,drive}] of players.entries()){
  await page.waitForFunction(()=>window.lab.frame.coop.peers.filter(p=>p.online&&p.actors.length===2).length===3);
  assert.equal((await frame(page)).coop.enemies.length,16);
  assert.equal(await page.evaluate(()=>document.hidden),false);
  await drive.walk([155,235,330,410][index]);
 }
 const profiles=await measureProfiles(players);
 await fs.writeFile(join(output,'profiles.json'),JSON.stringify(profiles,null,2)+'\n');
 const scene=await snapshot(host.page);
 await writeComparison(scene.images,profiles,scene.sameSimulationTick);
 assert.deepEqual(errors,[]);
 const result={
  field,players:4,characters:8,sharedEnemies:16,browser:browser.version(),
  workload:'four foreground local pages, simultaneous alternating left/right input, companions hold attacks',
  packRectArt:true,profilesOrder:order,sameSimulationTick:scene.sameSimulationTick,reusedPixelsIdentical:true,profiles,
 };
 await fs.writeFile(join(output,'browser.json'),JSON.stringify(result,null,2)+'\n');
}finally{
 await browser.close();
}
