import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';

const [input, output]=process.argv.slice(2);
assert(input&&output,'Usage: node test_campaign_legend_atlas.mjs SAVE.json OUTPUT.json');
const bytes=await fs.readFile(input);
const saved=JSON.parse(bytes);
const read=async file=>JSON.parse(await fs.readFile(file,'utf8'));
const {nodes,quests,suspendedRegions}=await read('content/story-graph.json');
const regionByNode=new Map(nodes.map(node=>[node.id,node.region]));
const legends=(await read('content/field-boss-spawns.json')).fieldBosses
 .filter(boss=>boss.id.startsWith('legend-')&&!Object.hasOwn(suspendedRegions,regionByNode.get(boss.node)));
const ledger=new Map(legends.map(boss=>[boss.node,boss]));
const out=path.dirname(output);
await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'chrome'});
try{
 const page=await browser.newPage({viewport:{width:1240,height:940}});
 const errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 const atlas=page.locator('#worldAtlas'),search=page.locator('#atlasSearch'),fields=page.locator('#atlasField');
 const frame=()=>page.evaluate(()=>window.lab.frame);
 const wait=(fn,arg)=>page.waitForFunction(fn,arg,{timeout:18000});
 const waitForSave=()=>wait(({node,total})=>window.lab.frame.story?.node===node&&window.lab.frame.progression?.total===total,
  {node:saved.story.node,total:saved.progression.total});
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:51629/');
 await wait(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles(input);
 await waitForSave();
 await page.reload();
 await wait(()=>window.lab?.frame);
 await page.locator('#loadProgress').click();
 await waitForSave();
 const restored=await frame();
 assert.deepEqual(restored.story.quests,saved.story.quests);
 assert.deepEqual(restored.endgame.bosses,saved.endgame.bosses);
 assert.deepEqual(restored.endgame.weekly,saved.endgame.weekly);
 assert.deepEqual(restored.endgame.stygian,saved.endgame.stygian);
 await page.locator('#game').click();
 await page.keyboard.press('KeyM');
 await atlas.waitFor();
 for(const id of ['hidden-01','hidden-02','hidden-03']){
  assert.equal(await page.locator(`#atlasRegion option[value="${id}"]`).count(),1);
 }
 const overview=async()=>{
  const world=page.locator('#atlasWorld');
  if(await world.isEnabled())await world.click();
  await wait(()=>window.lab.frame.worldMap?.region==='world');
  await page.locator('#atlasLayer').selectOption('boss');
  await wait(()=>window.lab.frame.worldMap?.layer==='boss');
  await search.fill('地方伝説');
 };
 await overview();
 const visible=await fields.locator('option').evaluateAll(options=>options.map(option=>option.value).filter(Boolean));
 assert.deepEqual(visible.sort(),[...ledger.keys()].sort());
 assert.equal(visible.length,56);
 const tested=[];
 for(const boss of legends){
  await overview();
  await fields.selectOption(boss.node);
  await wait(node=>window.lab.frame.worldMap?.selected?.id===node,boss.node);
  const {selected,guide}=(await frame()).worldMap;
  assert.equal(selected.boss.id,boss.id);
  assert.equal(selected.boss.kind,'legend');
  assert.ok(selected.entrances.length,boss.id);
  assert.ok(restored.endgame.bosses[boss.id].clears>0);
  assert.ok(['ready','here'].includes(guide.status),JSON.stringify({boss:boss.id,guide}));
  const access=selected.boss.accessQuests??[];
  for(const id of access){
   const title=quests.find(q=>q.id===id).name;
   assert.ok((await page.locator('#atlasBossCommissions').textContent()).includes(title),id);
  }
  if(boss.node==='frost-mushteshir-inner-chamber')await atlas.screenshot({path:path.join(out,'frostmoon-legend-map.png')});
  tested.push({id:boss.id,node:boss.node,clears:restored.endgame.bosses[boss.id].clears,access,
   finalApproach:guide.stops.at(-1)?.from??null,entrances:selected.entrances.length});
 }
 assert.deepEqual(errors,[]);
 const reports=Object.values(restored.story.quests).filter(quest=>quest.status==='complete').length;
 await fs.writeFile(output,JSON.stringify({
  sourceSha256:createHash('sha256').update(bytes).digest('hex'),search:'地方伝説',matches:visible.length,
  reports,hiddenRegions:3,tested,errors
 },null,2)+'\n');
 console.log('Chrome restored',reports,'reports and searched all',visible.length,'local legends on the world atlas.');
}finally{
 await browser.close();
}
