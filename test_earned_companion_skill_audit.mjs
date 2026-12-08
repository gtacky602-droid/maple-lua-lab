import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [output]=process.argv.slice(2);
const {nodes}=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1200,height:940}});
const drive=waypointDriver(page,Object.fromEntries(nodes.map(node=>[node.id,node])));
const wait=(fn,arg)=>page.waitForFunction(fn,arg,{timeout:16000});
const frame=()=>page.evaluate(()=>window.lab.frame);
const errors=[];
page.on('pageerror',error=>errors.push(error.message));

try{
 await page.goto(process.env.LAB_URL);
 await wait(()=>window.lab?.frame);
 const {session}=await frame();
 await page.locator('#importSave').setInputFiles(join(output,'mitya-start.json'));
 await wait(old=>window.lab.frame.session!==old,session);
 await drive.waitNode('spine-shelter');
 assert.equal((await frame()).companion.id,'mitya');
 await page.locator('#allyFire').click();
 await wait(()=>window.lab.frame.holdAllyFire);
 await drive.cross('spine-trace-ridge');
 await drive.walk(728);
 const engaged=await wait(()=>{
  const f=window.lab.frame;
  if(f.fieldBoss?.move!=='RH01'||f.fieldBoss.tick<38||f.fieldBoss.tick>=58)return false;
  window.lab.action('hold_ally_fire');
  return {tick:f.fieldBoss.tick,travelerHp:f.actors[0].hp,companionHp:f.actors[1].hp};
 });
 const before=await engaged.jsonValue();
 await engaged.dispose();
 await wait(()=>window.lab.frame.actors[1].cd.skill3>9&&window.lab.frame.actors[1].y<477);
 const airborne=await frame();
 assert.equal(airborne.active,1);
 assert.equal(airborne.fieldBoss.move,'RH01');
 assert.equal(airborne.actors[1].cd.skill2??0,0);
 await page.locator('#game').screenshot({path:join(output,'mitya-hare-jump.png')});
 await wait(()=>window.lab.frame.fieldBoss?.move!=='RH01'||window.lab.frame.fieldBoss.tick>=66);
 const after=await frame();
 assert.equal(after.actors[1].hp,before.companionHp);
 assert.ok(after.actors[0].hp<before.travelerHp);
 assert.deepEqual(errors,[]);
 const proof={level:200,field:'spine-trace-ridge',attack:'RH01',enableAiAtTick:before.tick,
  jumpAtTick:airborne.fieldBoss.tick,jumpY:airborne.actors[1].y,companionDamage:0,
  travelerDamage:before.travelerHp-after.actors[0].hp,aiChoseJumpBeforeField:true};
 await fs.writeFile(join(output,'browser.json'),JSON.stringify(proof,null,2)+'\n');
 console.log('Chrome: Mitya jumped before the field boss hit while the Traveler took damage.');
}catch(error){
 console.error(await page.evaluate(()=>{
  const f=window.lab?.frame;
  return {node:f?.story?.node,move:f?.fieldBoss?.move,tick:f?.fieldBoss?.tick,
   holdAllyFire:f?.holdAllyFire,party:f?.actors?.map(a=>({x:a.x,y:a.y,hp:a.hp,cd:a.cd}))};
 }));
 throw error;
}finally{
 await browser.close();
}
