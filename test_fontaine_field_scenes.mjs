import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
import {compareOpeningPixels} from './tools/browser_opening_pixels.mjs';
import {waypointDriver} from './tools/browser_waypoint_test.mjs';

const read=async file=>JSON.parse(await fs.readFile(file,'utf8'));
const base=process.env.LAB_URL||'http://127.0.0.1:8769/';
const routeOutputs={'--early':'early-field-scenes','--oceanid-maguu':'oceanid-maguu-scenes',
 '--thunder-pyro':'thunder-pyro-scenes','--island-serpent':'island-serpent-scenes',
 '--sumeru-cavern':'sumeru-cavern-scenes','--sumeru-desert':'sumeru-desert-scenes',
 '--mondstadt-hypostasis':'mondstadt-hypostasis-scenes','--cryo-primo':'cryo-primo-field-scenes',
 '--inazuma-array-pair':'inazuma-array-pair-scenes','--fontaine-weakpoints':'fontaine-weakpoint-scenes',
 '--natlan-saurians':'natlan-saurian-scenes','--natlan-device-papilla':'natlan-device-papilla-scenes',
 '--atocpan':'atocpan-boss-scenes','--spirit-duckle':'spirit-duckle-scenes','--nod-machines':'nod-machines-scenes','--nod-light':'nod-light-scenes','--snez-bosses':'snez-boss-scenes','--wavebinder':'wavebinder-atlas-scenes','--sumeru-opening':'sumeru-opening-atlas-scenes',
 '--suanni-vigil':'suanni-vigil-atlas-scenes','--fontaine-land-legends':'fontaine-land-legend-scenes',
 '--fontaine-lake-legends':'fontaine-lake-legend-scenes','--chenyu-cineas':'chenyu-cineas-scenes',
 '--natlan-night-trials':'natlan-night-trial-scenes','--natlan-entry-legends':'natlan-entry-legend-scenes',
 '--natlan-final-legends':'natlan-final-legend-scenes','--nod-legends':'nod-legend-scenes',
 '--water-legends':'water-legend-scenes','--snez-legends':'snez-legend-scenes',
 '--final-legends':'final-legend-scenes','--white-pass-bosses':'white-pass-boss-scenes',
 '--windward-sifter':'windward-sifter-scenes','--crawler-hare':'crawler-hare-scenes',
 '--boulder-plate':'boulder-plate-scenes',
 '--tunigi-bygone':'tunigi-bygone-scenes',
 '--canopy-finale':'canopy-finale-scenes',
 '--sunset-moon-crab':'sunset-moon-crab-scenes'};
const routeOutput=routeOutputs[process.argv[2]];
const output='work/'+(routeOutput??'fontaine-field-scenes');
const scenes=await read('content/field-boss-scenes.json');
const openings={...await read('content/group-legend-openings.json'),...await read('content/field-boss-openings.json')};
const graph=await read('content/story-graph.json');
const nodes=Object.fromEntries(graph.nodes.map(node=>[node.id,node]));
const fontaineEntrances={
 'field-generator-field-chamber':['generator','fontaine-field'],
 'tulpa-field-grotto':['tulpa','fontaine-field'],
 'icewind-coppelia-field':['icewind','icewind-promenade'],
 'icewind-coppelius-field':['icewind','icewind-promenade'],
 'legatus-field-hall':['legatus','nostoi-castle-approach']
};
const cases=routeOutput
 ?Object.entries(await read(output+'/route.json')).flatMap(([id,row])=>[
   {...row,id,source:output+'/'+(row.saveKey??row.report.quest.replace('-commission',''))+'-ready.json'},
   ...(row.afterEntry?[{...row.afterEntry,id,afterReport:true,
    source:output+'/'+row.afterEntry.saveKey+'-ready.json'}]:[])
 ])
 :Object.entries(fontaineEntrances).map(([id,[seed,entrance]])=>({
   id,route:['fontaine-hub',entrance,id],source:'work/earned-fontaine-'+seed+'/'+seed+'-ready.json'
 }));
const profiles=['legacy','h48c32','h32c16'];
const placements=({parts})=>parts.map(({id,species,x,y,flip})=>({id,species,x,y,flip}));
const requestedCases=new Set(process.argv.slice(3));
assert.ok([...requestedCases].every(id=>cases.some(test=>test.id===id)),'Unknown arena in case filter');
const selectedCases=requestedCases.size?cases.filter(test=>requestedCases.has(test.id)):cases;
const browser=await chromium.launch({channel:'chrome',args:['--disable-accelerated-2d-canvas']});
const report={};
const questHints={
 'pyro-field-grotto':['pyro-commission','港の護送剣'],
 'oceanid-field-reservoir':['oceanid-commission','攻撃が通るのは水の幻形'],
 'maguu-field-dojo':['maguu-commission','納刀中に反撃'],
 'thunder-field-crest':['thunder-commission','床の予告が出た方向へ進む'],
 'pyro-hypostasis-field-terrace':['pyro-hypostasis-commission','炎蛇は同じ方向へ3射'],
 'hydro-hypostasis-field-cove':['hydro-hypostasis-commission','雨紋が示す3か所'],
 'wolflord-field-ruins':['wolflord-commission','黄金首は同じ向きに2発'],
 'ruin-serpent-field-pit':['ruin-serpent-commission','床の「出現」の印から離れ'],
 'electro-regisvine-field-cave':['electro-regisvine-commission','根元の核'],
 'aeonblight-field-chamber':['aeonblight-commission','胸部コア'],
 'dendro-hypostasis-field-den':['dendro-hypostasis-commission','核が地表に降り'],
 'wenut-field-cavern':['wenut-commission','砂の出現印'],
 'baptist-field-sanctuary':['baptist-commission','床に出る番号'],
 'anemo-field-basin':['anemo-commission','核が静止'],
 'electro-field-shelf':['electro-commission','足元の核'],
 'cryo-hypostasis-field-basin':['cryo-hypostasis-commission','三本の落氷'],
 'primo-field-vault':['primo-commission','反撃時間が1秒延び'],
 'array-field-court':['array-commission','機核が着地'],
 'bathysmal-field-sanctum':['bathysmal-commission','氷①・雷②'],
 'emperor-field-cove':['emperor-commission','双角の噴火の後'],
 'seahorse-field-cavern':['seahorse-commission','真珠に直接攻撃を2回'],
 'qucusaur-field-cavern':['qucusaur-commission','羽根を壊すと'],
 'yumka-field-ravine':['yumka-commission','炎の実は床の①から②の順'],
 'config-device-field-workshop':['config-device-commission','別々の直接攻撃を3回'],
 'papilla-field-hollow':['papilla-commission','菌獣影は着地印から離れる'],
 'atocpan-lava-field':['lava-dragon-commission','炎を別々に2回'],
 'atocpan-overseer-ruin':['overseer-commission','氷の直接攻撃で液流'],
 'spiritspeaker-field-grotto':['spiritspeaker-commission','狙うのは本体'],
 'nod-duckle-workyard':['knuckle-duckle-commission','2機を壊すと'],
 'nod-battleship-depot':['battleship-commission','炎で2層'],
 'nod-herra-terrace':['frostnight-herra-commission','一波目を跳び越え'],
 'nod-nightmare-shore':['whisperer-nightmares-commission','漁師2体を倒す'],
 'nod-moonfly-hollow':['moonfly-commission','少しでも回復'],
 'nod-gecko-depths':['moongecko-commission','岩元素で2層'],
 'immortal-construct-root-hollow':['immortal-construct-commission','本体に3回'],
 'flugel-tundra-basin':['flugel-commission','攻撃を2回'],
 'drifting-snow-court':['drifting-snow-commission','本体に3回'],
 'wavebinder-tide-cavern':['wavebinder-commission','雷の直接攻撃は2打分'],
 'asimon-field-ruins':['asimon-commission','外装が透けている間も核に攻撃が通る']
};

try{
 for(const {id,route,source,entryWarp,entryShelves,atlasSearch,soloEntry,directScene,afterReport,stageFilter,entryRide} of selectedCases){
  const views=scenes[id];
  const sceneryNode=afterReport?{...nodes[id],previewScenery:nodes[id].locationAfterReport.scenery}:nodes[id];
  const caseKey=afterReport?id+'#after':id;
  const context=await browser.newContext({viewport:{width:1400,height:900}});
  try{
   const page=await context.newPage();
   const errors=[];
   page.on('pageerror',error=>errors.push(error.message));
   const drive=waypointDriver(page,nodes,{walkTimeout:25000});
   await page.goto(base);
   await page.waitForFunction(()=>window.lab?.frame);
   await page.locator('#importSave').setInputFiles(source);
   await page.waitForFunction(()=>document.querySelector('#saveStatus').textContent.includes('ファイルの進行で町から再開'));
   await drive.waitNode(route[0]);
   const entryLevel=await page.evaluate(()=>window.lab.frame.progression.level);
   if(questHints[id]){
    const [quest,hint]=questHints[id];
    await page.locator(`[data-quest="${quest}"] small`).filter({hasText:hint}).waitFor({state:'attached'});
   }
   let stops=route.slice(1);
   if(entryWarp){
    assert.equal(stops[0],entryWarp);
    if(route[0]!==entryWarp)await drive.warp(entryWarp);
    stops=stops.slice(1);
   }
   if(!atlasSearch)for(const stop of stops){
    if(stop===id)for(const [x,y] of entryShelves??[]){
     await drive.walk(x);
     await drive.changeHeight(y);
    }
    await drive.cross(stop);
   }
   if(entryRide)assert.ok(drive.journeys.some(([, ,mode])=>mode===entryRide),id+' did not use '+entryRide);
   if(soloEntry)assert.ok(await page.evaluate(()=>window.lab.frame.storyTravelerTrial));
   await page.locator('#game').click();
   await page.keyboard.press('KeyM');
   if(atlasSearch){
    await page.locator('#atlasWorld').click();
    await page.locator('#atlasLayer').selectOption('boss');
    await page.locator('#atlasSearch').fill(atlasSearch);
    await page.locator('#atlasField').selectOption(id);
   }
   const compareLink=page.locator('#atlasBackgroundCompare[href*="'+id+'"]');
   const [view]=await Promise.all([page.waitForEvent('popup'),compareLink.click()]);
   view.on('pageerror',error=>errors.push(error.message));
   const waitScene=(key,camera)=>view.waitForFunction(([id,key,camera])=>{
    const a=window.mapArt;
    return a?.ready&&a.node===id&&a.weeklyScene===key&&a.backgroundState==='ready'&&
      (camera===undefined||a.camera===camera);
   },[id,key,camera]);
   const result=()=>view.evaluate(()=>window.mapArt);
   await waitScene('');
   const initial=await result();
   if(nodes[id].locationAfterReport){
    assert.equal(await view.locator('#sceneryPhase').inputValue(),afterReport?'after':'before');
   }
   assert.deepEqual(initial.placements,placements(openings[id]));
   await view.locator('#decodedBackground').setChecked(false);
   await view.locator('#matchSpritePng').setChecked(false);
   const stages={};
   for(const [key,scene] of Object.entries(views).sort(([,a],[,b])=>a.order-b.order)){
    if(stageFilter&&!stageFilter.includes(key))continue;
    const layer=await read(`${output}/${id}-${key}.json`);
    const offscreenCues=layer.png.filter(({kind,x,y,w,h})=>kind==='rect'
      &&(x+w<=0||x>=960||y+h<=0||y>=540)).length;
    await view.selectOption('#weeklyScene',key);
    await waitScene(key,scene.camera);
    assert.deepEqual((await result()).placements,placements(scene));
    const hasTintedStars=scene.parts.some(part=>part.starTint);
    assert.equal(await view.locator('#sourceViewLabel').innerText(),hasTintedStars?'元PNG＋戦闘中の元素星':'元PNG');
    const comparison={};
    for(const profile of profiles){
     await view.selectOption('#profile',profile);
     await view.waitForFunction(profile=>window.mapArt?.ready&&window.mapArt.profile===profile,profile);
     const pixels=await compareOpeningPixels(view,layer.png,layer[profile],sceneryNode,scene.camera);
     assert.deepEqual(pixels,{png:0,rect:0},`${id} ${key} ${profile}`);
     const rectangles=layer[profile].filter(d=>d.kind==='rect').length-offscreenCues;
     const cost=await view.locator('#viewportCost').innerText();
     if(scene.clearedQuest){
      assert.equal(rectangles,0);
      assert.equal(cost,'決着後の会場・勝負ゲージ 0');
     }else{
      assert.match(cost,new RegExp('矩形 '+rectangles.toLocaleString('ja-JP')+'個'));
     }
     comparison[profile]={rectangles,differentPixels:pixels};
     if(scene.parts.length){
      await view.locator('#measureSprite').click();
      const {overlapPercent,meanRgbError}=JSON.parse(await view.locator('#spriteFidelity').getAttribute('data-result'));
      assert.ok(Number.isFinite(overlapPercent)&&Number.isFinite(meanRgbError));
      Object.assign(comparison[profile],{spriteOverlapPercent:overlapPercent,meanRgbError});
     }else{
      assert.ok(await view.locator('#fidelityControls').isHidden());
      if(scene.clearedQuest){
       assert.ok(!scene.captions && Object.values(layer).every(draws=>draws.length===0));
      }else{
       assert.ok(scene.captions.some(cue=>nodes[id].swim?cue.kind==='effect':id==='wenut-field-cavern'
        ?cue.color==='#302235'&&cue.w===32:cue.text===(id==='nod-nightmare-shore'?'裂け目':'出現')));
      }
      assert.ok(!layer.png.some(draw=>draw.kind==='boss_sprite'));
     }
    }
    if(scene.parts.length>1){
     const selectBoth=['oceanid-field-reservoir','maguu-field-dojo','bathysmal-field-sanctum',
      'qucusaur-field-cavern','yumka-field-ravine','config-device-field-workshop','atocpan-overseer-ruin','spiritspeaker-field-grotto','nod-duckle-workyard',
      'nod-nightmare-shore','nod-gecko-depths','immortal-construct-root-hollow','flugel-tundra-basin',
      'drifting-snow-court','wavebinder-tide-cavern','windrest-vigil-court','chizhang-legend-terrace',
      'witztli-tristars-camp','atocpan-battlegoat-ironclaw-field','fairy-knight-twins-legend-court',
      'swords-of-the-gorge-legend-rift','sne-novokichev-ore-yard'].includes(id);
     const subjects=selectBoth?scene.parts:scene.parts.slice(-1);
     for(const part of subjects){
      await view.selectOption('#liveSubject',part.id);
      assert.equal((await result()).shownCount,1);
      assert.ok((await view.locator('#liveSubject option:checked').innerText()).includes(part.name));
     }
     await view.selectOption('#liveSubject','');
     await waitScene(key,scene.camera);
     assert.equal((await result()).shownCount,scene.parts.length);
    }
    await view.locator('main').screenshot({path:`${output}/${id}${afterReport?'-after':''}-${key}.png`});
    stages[key]={label:scene.label,move:scene.move,tick:scene.tick,camera:scene.camera,comparison};
   }
   const direct=directScene||((entryWarp||atlasSearch)&&'second-strike');
   if(direct){
    const url=new URL(view.url());
    url.searchParams.set('weeklyScene',direct);
    await view.goto(url.href);
    await waitScene(direct,views[direct].camera);
    assert.deepEqual((await result()).placements,placements(views[direct]));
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
   report[caseKey]={entryLevel,route,stages,openingRestored:true,narrowViewport:true,
    ...(entryRide&&{traversedRide:entryRide}),
    ...(nodes[id].locationAfterReport&&{background:initial.backgroundFile,afterReport:Boolean(afterReport)}),
    ...(direct&&{directSceneRestored:true}),...(soloEntry&&{soloEntry:true})};
   console.log(caseKey,Object.keys(stages).length,'scenes matched');
  }finally{
   await context.close();
  }
 }
 await fs.writeFile(`${output}/${requestedCases.size?'browser-selected':'browser'}.json`,JSON.stringify(report,null,2)+'\n');
}finally{
 await browser.close();
}
