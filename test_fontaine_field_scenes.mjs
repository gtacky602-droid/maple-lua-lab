import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {compareOpeningPixels} from './tools/browser_opening_pixels.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const read=async file=>JSON.parse(await fs.readFile(file,'utf8'));
const base=process.env.LAB_URL||'http://127.0.0.1:8769/';
const output='work/fontaine-field-scenes';
const scenes=await read('content/field-boss-scenes.json');
const openings=await read('content/field-boss-openings.json');
const graph=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const entrances={
 'field-generator-field-chamber':['generator','fontaine-field'],
 'tulpa-field-grotto':['tulpa','fontaine-field'],
 'icewind-coppelia-field':['icewind','icewind-promenade'],
 'icewind-coppelius-field':['icewind','icewind-promenade'],
 'legatus-field-hall':['legatus','nostoi-castle-approach']
};
const profiles=['legacy','h48c32','h32c16'];
const placements=({parts})=>parts.map(({id,species,x,y,flip})=>({id,species,x,y,flip}));
const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
const report={};

try{
 for(const [id,views] of Object.entries(scenes)){
  const context=await browser.newContext({viewport:{width:1400,height:900}});
  try{
   const page=await context.newPage();
   const errors=[];
   page.on('pageerror',error=>errors.push(error.message));
   const drive=waypointDriver(page,nodes,{walkTimeout:25000});
   const [seed,entrance]=entrances[id];
   await page.goto(base);
   await page.waitForFunction(()=>window.lab?.frame);
   await page.locator('#importSave').setInputFiles(`work/earned-fontaine-${seed}/${seed}-ready.json`);
   await drive.waitNode('fontaine-hub');
   const entryLevel=await page.evaluate(()=>window.lab.frame.progression.level);
   await drive.cross(entrance);
   await drive.cross(id);
   await page.locator('#game').click();
   await page.keyboard.press('KeyM');
   const [view]=await Promise.all([page.waitForEvent('popup'),page.locator('#atlasBackgroundCompare').click()]);
   view.on('pageerror',error=>errors.push(error.message));
   const waitScene=(key,camera)=>view.waitForFunction(([id,key,camera])=>{
    const a=window.mapArt;
    return a?.ready&&a.node===id&&a.weeklyScene===key&&a.backgroundState==='ready'&&
      (camera===undefined||a.camera===camera);
   },[id,key,camera]);
   const result=()=>view.evaluate(()=>window.mapArt);
   await waitScene('');
   const initial=await result();
   assert.deepEqual(initial.placements,placements(openings[id]));
   await view.locator('#decodedBackground').setChecked(false);
   await view.locator('#matchSpritePng').setChecked(false);
   const stages={};
   for(const [key,scene] of Object.entries(views).sort(([,a],[,b])=>a.order-b.order)){
    const layer=await read(`${output}/${id}-${key}.json`);
    await view.selectOption('#weeklyScene',key);
    await waitScene(key,scene.camera);
    assert.deepEqual((await result()).placements,placements(scene));
    const comparison={};
    for(const profile of profiles){
     await view.selectOption('#profile',profile);
     await view.waitForFunction(profile=>window.mapArt?.ready&&window.mapArt.profile===profile,profile);
     const pixels=await compareOpeningPixels(view,layer.png,layer[profile],nodes[id],scene.camera);
     assert.deepEqual(pixels,{png:0,rect:0},`${id} ${key} ${profile}`);
     const rectangles=layer[profile].filter(d=>d.kind==='rect').length;
     assert.match(await view.locator('#viewportCost').innerText(),new RegExp(rectangles.toLocaleString('ja-JP')+'個'));
     await view.locator('#measureSprite').click();
     const {overlapPercent,meanRgbError}=JSON.parse(await view.locator('#spriteFidelity').getAttribute('data-result'));
     assert.ok(Number.isFinite(overlapPercent)&&Number.isFinite(meanRgbError));
     comparison[profile]={rectangles,differentPixels:pixels,spriteOverlapPercent:overlapPercent,meanRgbError};
    }
    if(scene.parts.length>1){
     await view.selectOption('#liveSubject',scene.parts.at(-1).id);
     assert.equal((await result()).shownCount,1);
     await view.selectOption('#liveSubject','');
    }
    await view.locator('main').screenshot({path:`${output}/${id}-${key}.png`});
    stages[key]={label:scene.label,move:scene.move,tick:scene.tick,camera:scene.camera,comparison};
   }
   await view.selectOption('#weeklyScene','');
   await waitScene('',initial.camera);
   assert.deepEqual((await result()).placements,initial.placements);
   await view.setViewportSize({width:390,height:844});
   assert.ok(await view.evaluate(()=>{
    const [png,rect]=['png','rect'].map(id=>document.getElementById(id).getBoundingClientRect());
    return png.width===rect.width&&png.bottom<=rect.top&&rect.right<=innerWidth;
   }));
   assert.deepEqual(errors,[]);
   report[id]={entryLevel,route:['fontaine-hub',entrance,id],stages,openingRestored:true,narrowViewport:true};
   console.log(id,Object.keys(stages).length,'scenes matched');
  }finally{
   await context.close();
  }
 }
 await fs.writeFile(`${output}/browser.json`,JSON.stringify(report,null,2)+'\n');
}finally{
 await browser.close();
}
