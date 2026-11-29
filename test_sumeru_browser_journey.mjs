import assert from 'node:assert/strict';
import {runBrowserCampaign} from './tools/browser_campaign_test.mjs';

const hub='sumeru-hub', roots='sumeru-river-roots', bank='sumeru-river-bank';
const junction='sumeru-canopy-junction', slope='sumeru-root-slope', branch='sumeru-branch-run';
const stop='sumeru-observation-stop', approach='sumeru-observatory-approach';
const terrace='sumeru-observatory-terrace', observatory='sumeru-sky-observatory';
const river='sum-wp-28740', fork='sum-wp-28741', lookout='sum-wp-28745';
const forest='sumeru-north-forest-floor', terraces='sumeru-north-bank-terraces', high='sites-hunt-28753';
const rainforest='sumeru-field', entry='fontaine-entry', destination='fontaine-hub';
const leaf='sumeru-leaf-crossing', canopy='sumeru-forest-levels', survey='sumeru-observatory-map';
const collei='sum-collei-guide', wanderer='sum-wanderer-observation', quay='sum-mapped-north-quay';
const visitors='sum-fungus-visitors', kaveh='sum-kaveh-model', nahida='sum-nahida-map';
const quests=[leaf,canopy,survey,collei,wanderer,quay,visitors,kaveh,nahida];
const output=process.env.LAB_TEST_OUTPUT||'work/sumeru-browser-journey';

await runBrowserCampaign({
 previous:process.env.LAB_INAZUMA_OUTPUT||'work/inazuma-browser-journey',
 sourceName:'sumeru-save.json',
 output,
 start:{node:hub,level:60},
 async play({page,drive,frame,focus,key,hold,wait,cross,collect,quest,mark,marked,checkpoint,
  openMap,select,closeMap,data,finish,stage,shot}) {
  const {walk,changeHeight,count,warp,actor}=drive;
  const hunts=data.hunts??=[];
  const guides=data.guides??={};

  async function point(x,y){
   await walk(x);
   await wait(()=>{
    const f=window.lab.frame;
    return f.actors.find(a=>a.id===f.active).ground;
   });
   await changeHeight(y);
  }

  async function inspect(id,n,x,y=480,label){
   await point(x,y);
   await collect(x,label);
   if(n!==undefined)await count(id,n);
  }

  async function auto(on){
   if((await frame()).auto===on)return;
   await page.locator('#auto').click();
   await wait(on=>window.lab.frame.auto===on,on);
  }

  async function clearWithAuto(id,n){
   await auto(true);
   try {
    await wait(({id,n})=>window.lab.frame.story.quests[id]?.count>=n,{id,n},35000);
   } finally {
    await auto(false);
   }
  }

  async function fight(x,kills,y=480){
   if((await frame()).kills>=kills)return;
   await point(x,y);
   await key('KeyK');
   await focus();
   await hold('KeyJ',()=>wait(n=>window.lab.frame.kills>=n,kills));
  }

  async function inspectGuide(id,key=id){
   const guide=await select(id);
   guides[key]={status:guide.status,reason:guide.reason,stops:guide.stops.map(stop=>[stop.id,stop.mode])};
   return guide;
  }

  await quest(leaf,async()=>{
   await cross(roots);
   await inspect(leaf,1,315);
   await inspect(leaf,2,714,391);
   await inspect(leaf,3,924,391);
   assert.ok((await frame()).platforms.some(p=>p.leafBridge&&!p.preview));
   await cross(bank);
   await walk(332);
   await key('KeyJ');
   await point(778,390);
   await key('KeyJ');
   await clearWithAuto(leaf,4);
   await inspect(leaf,5,1350);
   await cross(hub);
  });

  await quest(canopy,async()=>{
   await cross(junction);
   await inspect(canopy,1,330);
   await inspect(canopy,undefined,726,388);
   await wait(()=>window.lab.frame.storyAirflow?.selection==='葉だけ開く');
   await page.locator('#airflowCommit').click();
   await wait(()=>window.lab.frame.storyNotice?.includes('向きと羽根'));
   await count(canopy,1);
   for(const choice of ['羽根だけ回す','葉を開き、羽根を回す']){
    await key('KeyG');
    await wait(choice=>window.lab.frame.storyAirflow?.selection===choice,choice);
   }
   await page.locator('#airflowCommit').click();
   await count(canopy,2);
   await cross(slope);
   await inspect(canopy,3,824,390);
   await cross(stop,branch);
   await inspect(canopy,4,653,302);
   await cross(stop);
   await inspect(canopy,5,823,390);
   await cross(junction,stop,hub);
   data.canopyRoutes=true;
  });

  await quest(survey,async()=>{
   await cross(stop,approach);
   for(const [guard,x,y] of [[1,277,480],[2,771,390],[3,1372,391]]){
    await point(x,y);
    await key('KeyK');
    const spawn='sumeru-observatory-guard-'+guard;
    await hold('KeyJ',()=>wait(({id,spawn})=>{
     const progress=window.lab.frame.story.quests[id];
     return progress.count>=1||progress.sweep?.[spawn];
    },{id:survey,spawn}));
   }
   await count(survey,1);
   await cross(terrace);
   await walk(853);
   await clearWithAuto(survey,2);
   await inspect(survey,3,1525,390);
   await cross(observatory);
   await inspect(survey,4,826,391);
   await cross(hub);
  });

  await quest(collei,async()=>{
   await inspect(collei,1,515);
   await cross('sum-collei-trail');
   await inspect(collei,undefined,647,396,'三つ石を目印に選ぶ');
   await wait(()=>window.lab.frame.storyNotice?.includes('分けにくかった'));
   await count(collei,1);
   await inspect(collei,2,441,480,'青い色糸を目印に選ぶ');
   await inspect(collei,3,982,480,'屋根の下で休む');
   await cross('sum-collei-rainfork');
   await inspect(collei,4,331,480,'コレイと雨の様子を確かめる');
   await inspect(collei,undefined,506,389,'川沿いの予定道を確かめる');
   await wait(()=>window.lab.frame.storyNearbyPortal?.available===false);
   await key('KeyF');
   await wait(()=>window.lab.frame.storyNotice?.includes('増水'));
   await inspect(collei,5,802,480,'根の下を通る迂回路を選ぶ');
   await drive.cross('sum-collei-welcome',1272);
   await inspect(collei,6,512,480,'コレイと新人の案内を始める');
   await shot('rainfork-welcome');
   await cross(hub);
   data.colleiFloodDetour=true;
  });

  await quest(wanderer,async()=>{
   await inspect(wanderer,1,415);
   await cross('sum-wanderer-trail');
   await inspect(wanderer,2,287);
   await inspect(wanderer,3,607,396);
   await point(711,303);
   await inspect(wanderer,4,942,303);
   await inspect(wanderer,5,1251);
   await cross('sum-wanderer-hollow');
   await inspect(wanderer,6,273);
   await inspect(wanderer,7,452);
   await point(698,390);
   await point(868,297);
   await inspect(wanderer,8,1079,297);
   await cross(hub);
  });

  await quest(quay,async()=>{
   await cross(river,fork,'sum-wp-28701','sum-wp-69098');
   await inspect(quay,5,775);
   await cross('sum-wp-28701',fork,river,hub);
  });

  await quest(visitors,async()=>{
   const kills=(await frame()).kills;
   await inspect(visitors,1,231);
   await cross('sum-visitors-meadow');
   await fight(553,kills+4);
   await count(visitors,2);
   await inspect(visitors,3,1028);
   await cross('sum-visitors-terrace');
   await fight(274,kills+5);
   await point(585,391);
   await fight(622,kills+6,391);
   await point(871,299);
   await fight(938,kills+7,299);
   await count(visitors,4);
   await inspect(visitors,5,1152,299);
   await cross('sum-visitors-store');
   for(const [x,n] of [[299,8],[507,9],[713,10]])await fight(x,kills+n);
   await count(visitors,6);
   for(const [x,n] of [[919,7],[1006,8],[1124,9],[1326,10],[1006,11]])await inspect(visitors,n,x);
   await cross(hub);
  });

  await quest(kaveh,async()=>{
   await cross('sum-kaveh-workshop');
   await inspect(kaveh,1,450,480,'閲覧室の模型を見せてもらう');
   await collect(450,'模型を拡大して駒を動かす');
   await page.locator('#readingModel').waitFor();
   for(const [station,choice] of [['shelves','wall'],['window','inward'],['seat','aisle']]){
    await page.locator(`[data-model-to="${station}"]`).click();
    await wait(station=>window.lab.frame.storyKavehModel?.here.id===station,station);
    await page.locator('#readingModelPart').selectOption(choice);
    await wait(choice=>window.lab.frame.storyKavehModel?.selected===choice,choice);
   }
   await wait(()=>window.lab.frame.storyKavehModel?.result.ready);
   await page.locator('#readingModel').screenshot({path:output+'/reading-room-model.png'});
   await page.locator('#readingModelConfirm').click();
   await count(kaveh,2);
   await cross(hub);
  });

  await quest(nahida,async()=>{
   await inspect(nahida,1,950,480,'ナヒーダに発見の話を聞く');
   await collect(950,'絵地図を開く');
   await page.locator('#discoveryMap').waitFor();
   for(const [card,method] of [['leaf','below'],['roots','steps'],['branches','sound']]){
    await page.locator(`[data-discovery-pick="${card}"]`).click();
    await page.locator(`[data-discovery-method="${card}"]`).selectOption(method);
    await wait(({card,method})=>window.lab.frame.storyDiscoveryMap?.cards.find(item=>item.id===card)?.method===method,{card,method});
   }
   await point(950,480);
   await page.locator('#discoveryMapConfirm').click();
   await count(nahida,2);
  });

  if(!marked('fontaine-level-gate')){
   stage('Fontaine level gate');
   await cross(rainforest);
   await walk(1380);
   const gate=(await frame()).storyNearbyPortal;
   assert.deepEqual([gate.to,gate.level,gate.available],[entry,80,false]);
   await key('KeyF');
   assert.equal((await frame()).story.node,rainforest);
   await cross(hub,river,fork);
   await openMap('hunt');
   for(const [id,level] of [[forest,69],[terraces,74],[high,79]]){
    const guide=await inspectGuide(id,id+'-before-hunt');
    const current=(await frame()).progression.level;
    assert.equal(guide.status,current>=level?'ready':'blocked');
    if(guide.status==='blocked')assert.equal(guide.reason,'必要Lv'+level);
   }
   await closeMap();
   await cross(river,hub);
   await checkpoint('fontaine-level-gate');
  }

  for(const [site,parent,threshold] of [[forest,fork,74],[terraces,lookout,79],[high,fork,80]]){
   stage(site);
   if((await frame()).progression.level>=threshold)continue;
   if(hunts.every(hunt=>hunt.site!==site)){
    await cross(river,fork);
    if(parent===lookout)await cross(lookout);
   }else{
    await warp(parent);
   }
   while((await frame()).progression.level<threshold){
    await cross(site);
    const before=await mark('hunt-start');
    await auto(true);
    const started=(await frame()).t;
    await wait(({t,threshold})=>{
     const f=window.lab.frame,a=f.actors[f.active-1];
     return f.progression.level>=threshold||f.t-t>=75||a.hp<65;
    },{t:started,threshold},150000);
    await auto(false);
    const after=await mark('hunt-stop');
    assert.equal(after.returns,0);
    assert.ok(after.kills>before.kills||(await actor()).hp<65);
    hunts.push({site,kills:after.kills-before.kills,exp:after.killExp-before.killExp,
     luaSeconds:Math.round((after.luaSeconds-before.luaSeconds)*100)/100});
    await cross(parent);
    await warp(hub);
    const level=(await frame()).progression.level;
    await checkpoint(level>=threshold?'lv'+threshold:'hunt-return-'+hunts.length);
    if(level<threshold)await warp(parent);
   }
  }

  stage('Fontaine crossing');
  await openMap('all','region-05');
  const route=await inspectGuide(destination);
  assert.equal(route.status,'ready');
  assert.deepEqual(route.stops.map(stop=>[stop.id,stop.mode]),[[rainforest,'walk'],[entry,'walk'],[destination,'walk']]);
  await page.locator('#worldAtlas').screenshot({path:output+'/fontaine-guide.png'});
  await closeMap();
  await cross(rainforest,entry,destination);
  await finish({node:destination,name:'fontaine-save',level:80,quests,nextQuest:'fontaine-moon-parcel'});
 }
});
