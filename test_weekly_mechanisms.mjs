import {compareOpeningPixels} from './tools/browser_opening_pixels.mjs';
import {waypointDriver,holdPortalFrame} from './tools/browser_waypoint_test.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';

const base=process.env.LAB_URL||'http://127.0.0.1:9117/';
const output=process.env.LAB_MECHANISM_OUTPUT||'evidence';
const selected=process.env.LAB_MECHANISM_ROOMS?.split(',');
const scenes=JSON.parse(await fs.readFile('content/weekly-opening-parts.json','utf8'));
const graph=JSON.parse(await fs.readFile('content/story-graph.json','utf8'));
const nodes=Object.fromEntries(graph.nodes.map(n=>[n.id,n]));
const entrances={
 'buried-weaving-room':['liyue-harbor','loom-stopped'],
 'tide-calibration-hall':['liyue-harbor','surveyor-inspection'],
 'mond-gate-chess-court':['mond-town','gate-weekly-commission']
};
const profiles=['legacy','h48c32','h32c16'];
const load=async(id,stage)=>JSON.parse(await fs.readFile('work/weekly-mechanisms/'+id+(stage?'-'+stage:'')+'.json','utf8'));
const placements=parts=>parts.map(({id,species,x,y,flip})=>({id,species,x,y,flip}));
const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
const report={};
await fs.mkdir(output,{recursive:true});
try{
 for(const [id,scene] of Object.entries(scenes)){
  if(selected&&!selected.includes(id))continue;
  const page=await browser.newPage({viewport:{width:1420,height:920}});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  const before=await load(id,'');
  let view=page,enteredFrom=null;
  if(entrances[id]){
   const [hub,quest]=entrances[id];
   const drive=waypointDriver(page,nodes,{walkTimeout:25000});
   await page.goto(base);
   await page.waitForFunction(()=>window.lab?.frame);
   await page.locator('#importSave').setInputFiles('work/weekly-mechanisms/'+id+'-save.json');
   await drive.waitNode(hub);
   await drive.accept(quest);
   await page.selectOption('#renderMode','sprite');
   await holdPortalFrame(page);
   await drive.cross(id);
   const live=await page.evaluate(()=>window.lab.frame.draws);
   let at=0;
   for(const d of before.png){
    at=live.findIndex((candidate,i)=>i>=at&&Object.entries(d).every(([k,v])=>JSON.stringify(candidate[k])===JSON.stringify(v)));
    assert.notEqual(at,-1,id+' opening draw '+JSON.stringify(d));
    at++;
   }
   await page.locator('#game').click();
   await page.keyboard.press('KeyM');
   [view]=await Promise.all([page.waitForEvent('popup'),page.locator('#atlasBackgroundCompare').click()]);
   view.on('pageerror',error=>errors.push(error.message));
   enteredFrom=hub;
  }else{
   await view.goto(base+'map-art.html?placements=live&background=original&node='+id);
  }
  await view.waitForFunction(([node,n])=>window.mapArt?.node===node&&window.mapArt.count===n&&window.mapArt.backgroundState==='ready',[id,scene.parts.length]);
  if(await view.locator('#matchSpritePng').isChecked())await view.uncheck('#matchSpritePng');
  if(await view.locator('#decodedBackground').isChecked())await view.uncheck('#decodedBackground');
  const states={};
  async function compare(state,variant,refs){
   if(variant)await view.selectOption('#weeklyScene',variant);
   await view.waitForFunction(([stage,n])=>window.mapArt?.ready&&window.mapArt.weeklyScene===stage&&
    window.mapArt.count===n&&window.mapArt.backgroundState==='ready',[variant,state.parts.length]);
   const parts=await view.evaluate(()=>window.mapArt.placements);
   assert.deepEqual(parts,placements(state.parts));
   const pixels={};
   for(const profile of profiles){
    await view.selectOption('#profile',profile);
    await view.waitForFunction(profile=>window.mapArt?.ready&&window.mapArt.profile===profile,profile);
    const result=await compareOpeningPixels(view,refs.png,refs[profile],nodes[id]);
    assert.deepEqual(result,{png:0,rect:0},id+' '+variant+' '+profile+' '+JSON.stringify(result));
    const rectangles=refs[profile].filter(d=>d.kind==='rect').length;
    assert.ok((await view.locator('#viewportCost').innerText()).includes(rectangles.toLocaleString('ja-JP')+'個'));
    pixels[profile]={rectangles,differentPixels:result};
   }
   if(state.parts.length>1){
    for(const part of state.parts){
     await view.selectOption('#liveSubject',part.id);
     assert.equal(await view.evaluate(()=>window.mapArt.shownCount),1);
    }
    await view.selectOption('#liveSubject','');
   }
   await view.locator('main').screenshot({path:output+'/'+id+(variant?'-'+variant:'')+'-mechanisms.png'});
   return {parts,profiles:pixels};
  }
  states.opening=await compare(scene,'',before);
  for(const [key,value] of Object.entries(scene.views??{}).sort(([,a],[,b])=>a.order-b.order)){
   states[key]=await compare(value,key,await load(id,key));
  }
  if(scene.views){
   // Returning to the opening also invalidates the costs and individual-part choices.
   await view.selectOption('#weeklyScene','');
   await view.waitForFunction(n=>window.mapArt?.ready&&window.mapArt.count===n,scene.parts.length);
   assert.deepEqual(await view.evaluate(()=>window.mapArt.placements),placements(scene.parts));
   await view.setViewportSize({width:390,height:844});
   const stacking=await view.evaluate(()=>{
    const [a,b]=['png','rect'].map(id=>document.getElementById(id).getBoundingClientRect());
    return a.x===b.x&&a.width===b.width&&b.y>=a.bottom&&b.right<=innerWidth;
   });
   assert.ok(stacking);
   await view.locator('#weeklyScene').selectOption(Object.keys(scene.views).at(-1));
   await view.waitForFunction(()=>window.mapArt?.ready&&window.mapArt.weeklyScene!=='');
  }
  assert.deepEqual(errors,[]);
  report[id]={...states.opening,enteredFrom,views:Object.fromEntries(Object.entries(states).filter(([key])=>key!=='opening'))};
  if(view!==page)await view.close();
  await page.close();
  console.log(id,Object.keys(states));
 }
 await fs.writeFile(output+'/weekly-mechanism-placements.json',JSON.stringify(report,null,2)+'\n');
}finally{await browser.close()}
