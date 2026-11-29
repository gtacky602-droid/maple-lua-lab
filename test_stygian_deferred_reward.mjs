import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [input, output]=process.argv.slice(2);
assert(input&&output,'Usage: node test_stygian_deferred_reward.mjs SAVE.json OUTPUT.json');
const out=path.dirname(output);
await fs.mkdir(out,{recursive:true});
const raw=await fs.readFile(input);
const save=JSON.parse(raw);
assert.equal(save.inventory.items.length,80);
const { nodes }=JSON.parse(await fs.readFile('content/story-graph.json'));
const browser=await chromium.launch({channel:'chrome'});
try {
 const page=await browser.newPage({viewport:{width:1240,height:920}});
 const drive=waypointDriver(page,Object.fromEntries(nodes.map(n=>[n.id,n])));
 const frame=()=>page.evaluate(()=>window.lab.frame);
 const wait=(fn,arg)=>page.waitForFunction(fn,arg,{timeout:45000});
 const checkpoint=async()=>{
  await page.locator('#saveProgress').click();
  await wait(()=>document.getElementById('saveStatus').textContent.includes('保存しました'));
  return page.evaluate(()=>JSON.parse(localStorage.getItem('maple-lua-lab.checkpoint.v1')));
 };
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto(process.env.LAB_URL||'http://127.0.0.1:51627/');
 await wait(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles(input);
 await wait(total=>window.lab.frame.progression?.total===total,save.progression.total);
 await drive.waitNode('liyue-harbor');
 await drive.cross('liyue-stygian-deck');
 await page.locator('#stygianMode').selectOption('normal');
 await page.locator('#stygianSet').selectOption('troupe');
 await page.locator('#stygianStart').click();
 await wait(()=>window.lab.frame.endgameRun?.match==='beidou');
 await page.locator('#game').click();
 await page.evaluate(()=>{
  const held=new Set();
  function key(code,on){
   if(held.has(code)===on)return;
   if(on)held.add(code);else held.delete(code);
   window.dispatchEvent(new KeyboardEvent(on?'keydown':'keyup',{code,bubbles:true,cancelable:true}));
  }
  function loop(){
   const f=window.lab.frame, b=f.boss, v=f.endgameRun;
   if(v?.status!=='fighting'){
    for(const code of held)key(code,false);
    return;
   }
   const a=f.actors[f.active-1], dx=b.x-a.x;
   const approach=['approach','intro','recover'].includes(v.phase);
   const goal=b.x-Math.sign(dx||1)*74;
   key('KeyA',approach&&goal<a.x-8);
   key('KeyD',approach&&goal>a.x+8);
   key('KeyJ',v.phase==='recover'&&Math.abs(dx)<115&&dx*a.dir>=0);
   requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
 });
 await wait(()=>window.lab.frame.endgameRun?.status==='clear');
 const result=(await frame()).endgameRun.matchReward;
 assert.equal(result.bag,false);
 assert.equal(result.first,false);
 const message=await page.locator('#endgameRunStatus').textContent();
 assert.match(message,/バッグ満杯。町で空きを作り、聖遺物バッグの「未回収品を取り寄せる」/);
 await page.locator('#endgameRun').screenshot({path:out+'/deferred-reward.png'});
 await page.getByRole('button',{name:'挑戦入口に戻る',exact:true}).click();
 await wait(()=>window.lab.frame.stygianDesk);
 await drive.cross('liyue-harbor');
 const pending=await checkpoint();
 const award=pending.inventory.ground.find(({item})=>item.id===save.inventory.nextId);
 assert.equal(award.zone,'town');
 assert.equal(award.item.setId,'troupe');
 const spare=pending.inventory.items.find(item=>item.owner===0&&!item.locked);
 await page.getByText('聖遺物バッグ・5部位装備',{exact:true}).click();
 const item=page.locator('#inventoryRows').getByText(new RegExp(`^#${spare.id} `));
 await item.locator('..').getByRole('button',{name:/^売却/}).click();
 await wait(id=>!window.lab.frame.inventory.items.some(item=>item.id===id),spare.id);
 await page.getByRole('button',{name:'未回収品を取り寄せる（町）',exact:true}).click();
 await wait(id=>window.lab.frame.inventory.items.some(item=>item.id===id),award.item.id);
 await checkpoint();
 await page.reload();
 await wait(()=>window.lab?.frame);
 await page.locator('#loadProgress').click();
 await wait(id=>window.lab.frame.inventory?.items?.some(item=>item.id===id),award.item.id);
 const after=await checkpoint();
 assert.deepEqual(after.inventory.items.find(item=>item.id===award.item.id),award.item);
 assert.equal(after.endgame.stygian['beidou:normal'].clears,2);
 assert.deepEqual(after.story.quests,save.story.quests);
 assert.deepEqual(errors,[]);
 await fs.writeFile(output,JSON.stringify({
  sourceSha256:createHash('sha256').update(raw).digest('hex'),reward:result,message,artifactId:award.item.id,
  recoveredThroughUI:true,restored:true,errors
 },null,2)+'\n');
 console.log('Full-bag victory, recovery UI and saved artifact passed.');
} finally {
 await browser.close();
}
