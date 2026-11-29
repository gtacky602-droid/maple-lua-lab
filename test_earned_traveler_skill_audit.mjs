import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {join} from 'node:path';
import {chromium} from 'playwright';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const [output]=process.argv.slice(2);
const {nodes}=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const browser=await chromium.launch({headless:true,channel:'chrome'});
const page=await browser.newPage({viewport:{width:1240,height:930}});
const drive=waypointDriver(page,Object.fromEntries(nodes.map(node=>[node.id,node])));
const field='dawn-crystal-field',station='white-pass-station';
const errors=[];
page.on('pageerror',error=>errors.push(error.message));
const wait=(fn,arg)=>page.waitForFunction(fn,arg,{timeout:16000});
const frame=()=>page.evaluate(()=>window.lab.frame);
const use=async code=>{
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.press(code);
};
const skillNotice=page.locator('#skillCondition');

async function refused(code,word,id){
 await use(code);
 await wait(({word,id})=>{
  const f=window.lab.frame;
  return f.skillNotice?.includes(word)&&!f.macro&&!(f.actors[0].cd[id]>0);
 },{word,id});
 return (await frame()).skillNotice;
}

try {
 await page.goto(process.env.LAB_URL);
 await wait(()=>window.lab?.frame);
 const start=(await frame()).session;
 await page.locator('#importSave').setInputFiles(join(output,'browser-start.json'));
 await wait(id=>window.lab.frame.session!==id,start);
 await drive.waitNode(station);
 await page.locator('#allyFire').click();
 await wait(()=>window.lab.frame.holdAllyFire);
 await drive.warp(field);
 await drive.walk(169);
 const grounded=await refused('Digit1','空中で', 'SK34');
 const noBurning=await refused('Digit2','燃焼させて','SK45');
 assert.match(await skillNotice.textContent(),/燃焼させて/);
 await skillNotice.screenshot({path:join(output,'ashen-life-feedback.png')});
 await use('Space');
 await wait(()=>!window.lab.frame.actors[0].ground);
 await use('Digit1');
 await wait(()=>window.lab.frame.actors[0].cd.SK34>0&&!window.lab.frame.macro);
 await wait(()=>window.lab.frame.actors[0].ground);
 await drive.walk(170);
 await use('Digit3');
 await wait(()=>window.lab.frame.actors[0].cd.SK45>0&&!window.lab.frame.macro);
 const combined=await frame();
 assert.ok(combined.events.some(e=>e.kind==='cast:SK13'));
 assert.ok(combined.events.some(e=>e.kind==='cast:SK21'));
 assert.ok(combined.reactions.some(e=>e.kind==='burning'));
 await use('Digit4');
 await wait(()=>window.lab.frame.actors[0].cd.SK10>0&&!window.lab.frame.macro);
 assert.deepEqual(errors,[]);
 const proof={level:200,field,draftBalance:true,groundedGlideFeedback:grounded,
  missingBurningFeedback:noBurning,airborneGlideAccepted:true,burningMacroAccepted:true,
  followingSlotAccepted:true};
 await fs.writeFile(join(output,'browser.json'),JSON.stringify(proof,null,2)+'\n');
 console.log('Chrome verified the two rejected inputs, glide, Burning macro and subsequent slot.');
}catch(error){
 console.error(await page.evaluate(()=>{
  const f=window.lab?.frame;
  return {node:f?.story?.node,notice:f?.skillNotice,macro:f?.macro,cd:f?.actors?.[0]?.cd,
   reactions:f?.reactions?.slice(-5),recent:f?.events?.slice(-6)};
 }));
 throw error;
}finally{
 await browser.close();
}
