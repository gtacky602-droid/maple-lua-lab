import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import fs from 'node:fs/promises';
import path from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [file, output] = process.argv.slice(2);
assert(file && output,'Usage: node test_weekly_pending_artifacts.mjs SAVE.json OUTPUT.json');
const raw = await fs.readFile(file);
const saved = JSON.parse(raw);
const {nodes} = JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const home = nodes.find(node => node.id === 'fontaine-hub');
const gate = home.exits.find(edge => edge.to === 'knave-crimson-court');
const out = path.dirname(output);
await fs.mkdir(out,{recursive:true});
const browser = await chromium.launch({channel:'chrome'});
try {
 const page = await browser.newPage({viewport:{width:1240,height:940}});
 const drive = waypointDriver(page,Object.fromEntries(nodes.map(node=>[node.id,node])));
 const errors = [];
 page.on('pageerror',error=>errors.push(error.message));
 const frame = () => page.evaluate(()=>window.lab.frame);
 const desk = page.locator('#weeklyDesk');
 const attackWarning=page.locator('#weeklyAttackWarning');
 await page.goto(process.env.LAB_URL || 'http://127.0.0.1:51628/');
 await page.waitForFunction(()=>window.lab?.frame);
 await page.locator('#importSave').setInputFiles(file);
 await page.waitForFunction(total=>window.lab.frame.progression?.total===total,saved.progression.total);
 await drive.waitNode(home.id);
 await drive.walk(gate.x);
 await desk.waitFor();
 await page.locator('#weeklyDifficulty').selectOption('expert');
 const initial = await frame();
 assert.equal(initial.weeklyDesk.id,'boss-29091001');
 assert.equal(initial.artifactAttackBlocked,true);
 await attackWarning.waitFor();
 const warning = await attackWarning.textContent();
 assert.match(warning,/攻撃停止中。町でバッグに空きを作り、未回収品を取り寄せてください/);
 await desk.screenshot({path:path.join(out,'knave-pending-artifacts.png')});
 await page.setViewportSize({width:390,height:844});
 assert.ok(await desk.evaluate(el=>el.scrollWidth<=el.clientWidth && el.getBoundingClientRect().right<=innerWidth));
 await desk.screenshot({path:path.join(out,'knave-pending-artifacts-narrow.png')});

 const spare = saved.inventory.items.find(item=>item.owner===0&&!item.locked);
 assert.ok(spare);
 await page.getByRole('button',{name:'聖遺物バッグを開く',exact:true}).click();
 const item = page.locator('#inventoryRows').getByText(new RegExp(`^#${spare.id} `));
 await item.locator('..').getByRole('button',{name:/^売却/}).click();
 await page.waitForFunction(id=>!window.lab.frame.inventory.items.some(item=>item.id===id),spare.id);
 await page.getByRole('button',{name:'未回収品を取り寄せる（町）',exact:true}).click();
 await page.waitForFunction(()=>!window.lab.frame.artifactAttackBlocked);
 const ready = await frame();
 assert.equal(ready.weeklyDesk.id,initial.weeklyDesk.id);
 assert.equal(ready.inventory.ground.length,initial.inventory.ground.length-1);
 await attackWarning.waitFor({state:'hidden'});
 assert.ok(await page.locator('#weeklyChallengeStart').isEnabled());
 assert.deepEqual(errors,[]);
 await fs.writeFile(output,JSON.stringify({
  sourceSha256:createHash('sha256').update(raw).digest('hex'),
  boss:initial.weeklyDesk.id,pendingBefore:initial.inventory.ground.length,
  pendingAfter:ready.inventory.ground.length,warning,challengeReady:true,viewport390:true,errors
 },null,2)+'\n');
 console.log('Weekly desk explains the pending-artifact block and updates after the player recovers a drop.');
} finally {
 await browser.close();
}
