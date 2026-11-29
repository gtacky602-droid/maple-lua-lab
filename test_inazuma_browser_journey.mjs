import assert from 'node:assert/strict';
import {runBrowserCampaign} from './tools/browser_campaign_test.mjs';

const port='inazuma-port', road='inazuma-road', town='inazuma-town';
const clearing='inazuma-lantern-clearing', shore='inazuma-forest-shore';
const cave='inazuma-sea-cave', cape='inazuma-shiomi-cape';
const landing='ina-tea-landing', forks='ina-tea-crossroads';
const outer='inazuma-outer-shore', island='sites-hunt-18667', tsurumi='tsurumi-coast';
const entry='sumeru-entry', hub='sumeru-hub';
const lantern='inazuma-moving-lantern', maze='inazuma-torii-maze', contest='inazuma-lantern-contest';
const ayaka='ayaka-join', sayu='ina-sayu-quiet-route', tea='ina-walking-teahouse';
const fireworks='ina-window-fireworks', itto='ina-itto-three-games';
const quests=[lantern,maze,contest,ayaka,sayu,tea,fireworks,itto];
const output=process.env.LAB_TEST_OUTPUT||'work/inazuma-browser-journey';

await runBrowserCampaign({
 previous:process.env.LAB_LIYUE_OUTPUT||'work/liyue-browser-journey',
 sourceName:'inazuma-save.json',
 output,
 start:{node:port,level:40},
 async play({page,drive,button,frame,focus,key,hold,wait,cross,collect,quest,mark,marked,checkpoint,
  openMap,select,closeMap,data,finish,stage,shot}) {
  const {walk,changeHeight,count,warp,actor}=drive;
  const steps=data.hunting??=[];
  const guides=data.guides??={};

  async function collectStep(id,n,x,label){
   await collect(x,label);
   await count(id,n);
  }

  async function fight(x,fn,arg){
   await focus();
   await hold('KeyJ',async()=>{
    await walk(x);
    await wait(fn,arg);
   });
  }
  const phase=n=>wait(n=>window.lab.frame.storyContest?.stage===n,n);
  const round=n=>wait(n=>window.lab.frame.storyIttoGames?.round===n,n);

  async function warpWithin(id){
   if((await frame()).story.node!==id)await warp(id);
  }

  async function recordGuide(id,key=id){
   const guide=await select(id);
   guides[key]={status:guide.status,reason:guide.reason,stops:guide.stops.map(stop=>[stop.id,stop.mode])};
   return guide;
  }

  if(!marked(lantern)){
   await openMap('hunt');
   assert.equal((await recordGuide(outer,'outer-at-lv40')).reason,'必要Lv52');
   await closeMap();
  }

  await quest(lantern,async()=>{
   await walk(452);
   const x=(await frame()).storyPortLanternX;
   await wait(x=>window.lab.frame.storyPortLanternX>x+12,x);
   await collectStep(lantern,1,409,'綾華に話しかける');
   await cross(road,town,'inazuma-lantern-trail');
   await collectStep(lantern,2,305,'箱に残った葉っぱを調べる');
   await walk(670);
   await changeHeight(391);
   await collectStep(lantern,3,670);
   await collectStep(lantern,4,1100,'木の実の食べ跡を調べる');
   await cross(clearing);
   await collectStep(lantern,5,640,'中央の灯籠を調べる');
   await button('G：化け狸から絵を受け取る').click();
   await count(lantern,6);
   await cross(town,road,port);
  });

  await quest(maze,async()=>{
   const prints='inazuma-torii-footprints', statues='inazuma-torii-statues';
   const reflections='inazuma-torii-reflections', thicket='inazuma-torii-thicket';
   await cross(road,town,clearing,prints);
   await walk(1240);
   await wait(id=>window.lab.frame.storyNearbyPortal?.to===id&&window.lab.frame.storyNearbyPortal.available,statues);
   await key('KeyF');
   await wait(()=>window.lab.frame.storyForest?.looped&&window.lab.frame.actors[0].x<250);
   assert.equal((await frame()).story.node,prints);
   await collect(245,'綾華にヒントを聞く');
   await wait(()=>window.lab.frame.storyForest?.message.includes('足跡'));
   await collect(855,'右の岩のそばを調べる');
   await wait(()=>window.lab.frame.storyForest?.message.includes('葉の印はありません'));
   await count(maze,0);
   await collectStep(maze,1,485,'左の岩のそばを調べる');
   await cross(statues);
   await collectStep(maze,2,855,'右の石像を調べる');
   await cross(reflections);
   await collectStep(maze,3,445,'左の水たまりを調べる');
   await cross(thicket);
   for(const [i,x] of [[1,420],[2,785],[3,1130]]){
    await fight(x,({maze,id})=>window.lab.frame.story.quests[maze].forest.defeated[id],{maze,id:'inazuma-thicket-'+i});
   }
   await collectStep(maze,5,1280,'化け狸と話す');
   await cross(shore,town,road,port);
   data.forestLoopAndClues=true;
  });

  await quest(contest,async()=>{
   await cross(road,town,shore,cave);
   await collect(440,'親分に勝負を申し込む');
   await phase(1);
   await fight(716,()=>window.lab.frame.storyContest?.stage===2);
   await collect(760,'中央の灯籠を調べる');
   await wait(()=>window.lab.frame.storyContest?.message.includes('紙吹雪'));
   await count(contest,2);
   await collect(960,'右の灯籠を調べる');
   await phase(3);
   const before=(await frame()).progression.questXp;
   await fight(716,()=>window.lab.frame.storyContest?.stage===4);
   data.chapterBattleExp=(await frame()).progression.questXp-before;
   assert.equal(data.chapterBattleExp,335632);
   await cross(cape);
   await collectStep(contest,5,675,'海と町の灯りを眺める');
   const vista=page.locator('#capeVista');
   await vista.waitFor();
   await wait(()=>document.querySelector('#capeVista img').naturalWidth>0);
   await shot('shiomi-cape');
   await vista.getByRole('button').click();
   await vista.waitFor({state:'hidden'});
   await cross(cave,shore,town,road,port);
  });

  await quest(ayaka,async()=>{
   await cross(road,town);
   await collectStep(ayaka,1,250,'桜並木を調べる');
   await walk(570);
   await changeHeight(340);
   await collectStep(ayaka,2,570,'屋根越しの高台を調べる');
   await changeHeight(480);
   await collectStep(ayaka,3,1090,'海の坂を調べる');
   await collect(790,'橋から港を眺める');
   await button('港を見渡す橋に印を付ける').click();
   await count(ayaka,4);
   await cross(road,port);
  });
  assert.equal((await frame()).storyJoined.ayaka,true);

  if(!marked(sayu))await warpWithin(town);
  await quest(sayu,async()=>{
   await collectStep(sayu,1,346);
   await drive.cross('ina-sayu-watchpath',454);
   await collectStep(sayu,2,472);
   await walk(1012);
   await changeHeight(392);
   await collectStep(sayu,3,1012);
   await walk(1589);
   await wait(()=>window.lab.frame.actors[window.lab.frame.active-1].y===480);
   await collectStep(sayu,4,1589);
   await collectStep(sayu,5,1943);
   await drive.cross(town,2188);
   await collectStep(sayu,6,1135);
  });

  await quest(tea,async()=>{
   await collectStep(tea,1,169);
   await collectStep(tea,2,396);
   await cross(forks);
   await collectStep(tea,3,345);
   await walk(744);
   await changeHeight(403);
   await collectStep(tea,4,744);
   await cross(landing);
   await collectStep(tea,5,284);
   await walk(469);
   const board=page.locator('#teaCaseBoard');
   await board.waitFor();
   for(const id of ['ruts','dusk'])await board.locator(`[data-tea-evidence="${id}"]`).click();
   await page.locator('#teaEvidenceConfirm').click();
   await count(tea,6);
   await wait(()=>window.lab.frame.storyTeaCase?.parked===true);
   await collectStep(tea,7,600);
   await cross(town);
  });

  await quest(fireworks,async()=>{
   const beach='ina-firework-beach';
   await collectStep(fireworks,1,372);
   await cross('ina-firework-lookouts');
   await walk(616);
   await changeHeight(395);
   await collectStep(fireworks,2,616);
   await walk(814);
   await wait(()=>window.lab.frame.actors[window.lab.frame.active-1].y===395);
   await changeHeight(307);
   await collectStep(fireworks,3,1040);
   await walk(1608);
   await wait(()=>window.lab.frame.actors[window.lab.frame.active-1].ground);
   if((await actor()).y===480)await changeHeight(414);
   await collectStep(fireworks,4,1608);
   await cross(beach);
   await walk(475);
   await page.locator('#fireworkDesign').waitFor();
   await page.locator('#fireworkColor').selectOption('wisteria');
   await page.locator('#fireworkShape').selectOption('fan');
   await wait(()=>window.lab.frame.storyFireworkDesign?.color==='wisteria'&&window.lab.frame.storyFireworkDesign?.shape==='fan');
   await collect(475);
   await wait(()=>window.lab.frame.storyFireworkStatus?.phase==='burst');
   data.fireworkDesign=(await frame()).storyFireworkStatus.design;
   await shot('inazuma-firework');
   await count(fireworks,5);
   await cross(town);
  });

  await quest(itto,async()=>{
   await collectStep(itto,1,681);
   await cross('ina-festival-games');
   await collect(174);
   await round(1);
   await walk(263);
   await wait(()=>window.lab.frame.storyIttoGames.player===1);
   await walk(431);
   await changeHeight(396);
   await wait(()=>window.lab.frame.storyIttoGames.player===2);
   await walk(522);
   await changeHeight(310);
   await walk(588);
   await wait(()=>window.lab.frame.storyIttoGames.player===3);
   await walk(773);
   await wait(()=>window.lab.frame.storyIttoGames.player===4);
   await walk(905);
   await count(itto,2);

   await collect(174);
   await round(2);
   await hold('KeyJ',()=>walk(309));
   if((await frame()).story.quests[itto].count===2){
    await hold('KeyJ',()=>wait(()=>window.lab.frame.storyIttoGames.round!==2||window.lab.frame.storyIttoGames.player>=3));
   }
   if((await frame()).story.quests[itto].count===2){
    await walk(626);
    if((await frame()).storyIttoGames.round===2){
     await hold('Space',()=>wait(()=>{
      const f=window.lab.frame,a=f.actors[f.active-1];
      return f.storyIttoGames?.round!==2||(a.ground&&a.y===399);
     }));
    }
    if((await frame()).storyIttoGames.round===2)await hold('KeyJ',()=>count(itto,3));
   }

   await collect(174);
   await round(3);
   for(const x of [308,530,725]){
    await walk(x);
    await wait(()=>window.lab.frame.storyIttoGames?.helpReady);
    await collect(x);
   }
   await count(itto,4);
   data.ittoTitle=(await frame()).storyIttoGames.title;
   assert.equal(data.ittoTitle,'荒瀧三番勝負・全勝');
   await cross(town);
  });

  async function restock(){
   await warp(landing);
   await walk(600);
   let swappedAt;
   for(let member=0;member<2;member++){
    for(let n=0;n<6;n++){
     const {id,hp,maxhp}=await actor();
     if(hp===maxhp)break;
     await button('G：お茶を飲んで休む').click();
     await wait(({id,hp})=>window.lab.frame.actors.find(a=>a.id===id).hp>hp,{id,hp});
    }
    assert.equal((await actor()).hp,(await actor()).maxhp);
    if(swappedAt!==undefined)await wait(t=>window.lab.frame.t>=t+.8,swappedAt);
    const active=(await frame()).active;
    await key('KeyE');
    await wait(id=>window.lab.frame.active!==id,active);
    swappedAt=(await frame()).t;
   }
   data.teaTrips=(data.teaTrips??0)+1;
   await warp(port);
  }

  if(!marked('sumeru-level-gate')){
   stage('Lv60 exit');
   await walk(1380);
   const exit=(await frame()).storyNearbyPortal;
   assert.deepEqual([exit.to,exit.level,exit.available],[entry,60,false]);
   await key('KeyF');
   assert.equal((await frame()).story.node,town);
   await mark('sumeru-level-gate');
  }

  await warpWithin(port);
  if((await frame()).progression.level<56){
   await openMap('hunt');
   assert.equal((await recordGuide(island,'island-before-lv56')).reason,'必要Lv56');
   const guide=await recordGuide(outer);
   assert.equal(guide.status,'ready');
   assert.deepEqual(guide.stops.map(stop=>stop.id),[outer]);
   await closeMap();
  }

  for(const [site,threshold,x] of [[outer,56,450],[island,60,2450]]){
   stage(site);
   while((await frame()).progression.level<threshold){
    if((await frame()).actors.some(a=>a.hp<100))await restock();
    if(site===island)await cross(tsurumi);
    await cross(site);
    assert.equal((await frame()).total,36);
    await walk(x);
    const before=await mark('hunt-start');
    await page.locator('#auto').click();
    await wait(()=>window.lab.frame.auto);
    await wait(({t,threshold})=>{
     const f=window.lab.frame;
     return f.progression.level>=threshold||f.t-t>=75||f.actors.some(a=>a.hp<=65);
    },{t:(await frame()).t,threshold},130000);
    await page.locator('#auto').click();
    await wait(()=>!window.lab.frame.auto);
    const after=await mark('hunt-stop');
    const kills=after.kills-before.kills,exp=after.killExp-before.killExp;
    assert.ok(kills>0&&exp>0);
    assert.equal(after.returns,0);
    steps.push({site,kills,exp,luaSeconds:Math.round((after.luaSeconds-before.luaSeconds)*100)/100});
    if(site===island)await cross(tsurumi);
    await cross(port);
    const level=(await frame()).progression.level;
    await checkpoint(level>=threshold?'lv'+threshold:'hunt-return-'+steps.length);
   }
  }

  stage('Sumeru boat');
  await warpWithin(town);
  await openMap('all','region-04');
  const route=await recordGuide(hub);
  assert.equal(route.status,'ready');
  assert.deepEqual(route.stops.map(stop=>[stop.id,stop.mode]),[[entry,'boat'],[hub,'walk']]);
  await page.locator('#worldAtlas').screenshot({path:output+'/sumeru-boat-guide.png'});
  await closeMap();
  const crossing=cross(entry);
  const boarded=await wait(()=>window.lab.frame.storyLift?.boat&&window.lab.frame.storyLift);
  const ride=await boarded.jsonValue();
  assert.equal(ride.seconds,4.8);
  data.sumeruBoatSeconds=ride.seconds;
  await crossing;
  await cross(hub);
  await finish({node:hub,name:'sumeru-save',level:60,quests,nextQuest:'sumeru-leaf-crossing'});
 }
});
