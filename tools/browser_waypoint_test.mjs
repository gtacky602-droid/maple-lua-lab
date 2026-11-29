import assert from 'node:assert/strict';

export async function holdPortalFrame(page,action='story_nearby_portal'){
  // The server applies portal actions before simulation ticks. Capture that instant,
  // before moving bosses take their first step toward the player.
  let entered=false;
  const hold=route=>{
   const request=route.request().postDataJSON();
   if(request.actions?.includes(action))entered=true;
   return entered?route.continue({postData:JSON.stringify({...request,steps:0})}):route.continue();
  };
  await page.route('**/api/frame',hold);
  return ()=>page.unroute('**/api/frame',hold);
}

export function waypointDriver(page,nodes,{walkTimeout=12000}={}){
 const journeys=[];
 const node=()=>page.evaluate(()=>window.lab.frame.story.node);
 const actor=()=>page.evaluate(()=>{
  const f=window.lab.frame;
  return f.actors.find(a=>a.id===f.active);
 });
 const waitNode=id=>page.waitForFunction(id=>window.lab?.frame.story?.node===id,id);
 const count=(id,n)=>page.waitForFunction(([id,n])=>window.lab.frame.story.quests[id]?.count===n,[id,n]);
 const focusGame=()=>page.evaluate(()=>document.activeElement.blur());
 const choices=page.locator('#storyWaypointDestination');
 const waypointCount=page.locator('#storyWaypoints label');

 async function walk(x){
  await focusGame();
  // A delayed frame can carry the actor beyond a narrow gate before keyup arrives.
  for(let pass=0;pass<3;pass++){
   const start=(await actor()).x;
   if(Math.abs(start-x)<20)return;
   const key=start>x?'KeyA':'KeyD';
   await page.keyboard.down(key);
   try{
    await page.waitForFunction(([x,start])=>{
     const f=window.lab.frame;
     const a=f.actors.find(a=>a.id===f.active);
     return start>x?a.x<=x+15:a.x>=x-15;
    },[x,start],{timeout:walkTimeout});
   }finally{await page.keyboard.up(key)}
   await page.waitForFunction(()=>{
    const f=window.lab.frame;
    return !f.actors.find(a=>a.id===f.active).walk;
   },undefined,{timeout:walkTimeout});
   if(Math.abs((await actor()).x-x)<45)return;
  }
  assert.ok(Math.abs((await actor()).x-x)<45,'Could not stop near '+x);
 }

 const waitY=y=>page.waitForFunction(y=>{
  const f=window.lab.frame;
  return f.actors.find(a=>a.id===f.active).y===y;
 },y,{timeout:5000});

 async function changeHeight(y){
  const start=(await actor()).y;
  if(start===y)return;
  if(await page.evaluate(()=>Boolean(window.lab.frame.storySwim||window.lab.frame.storyToyDive))){
   if(Math.abs(start-y)<12)return;
   const key=start>y?'KeyW':'KeyS';
   await page.keyboard.down(key);
   try{
    await page.waitForFunction(([start,y])=>{
     const f=window.lab.frame;
     const a=f.actors.find(a=>a.id===f.active);
     return start>y?a.y<=y+7:a.y>=y-7;
    },[start,y],{timeout:6000});
   }finally{await page.keyboard.up(key)}
   return;
  }
  if(y===480){
   await page.keyboard.down('KeyS');
   await page.keyboard.press('Space');
   try{await waitY(y)}
   finally{await page.keyboard.up('KeyS')}
   return;
  }
  for(let attempt=0;attempt<3;attempt++){
   const previous=(await actor()).y;
   if(previous===y)return;
   await page.keyboard.down('Space');
   try{
    await page.waitForFunction(previous=>{
     const f=window.lab.frame,a=f.actors.find(a=>a.id===f.active);
     return a.y<previous && a.vy>=0;
    },previous,{timeout:6000});
   }finally{await page.keyboard.up('Space')}
   await page.waitForFunction(()=>{
    const f=window.lab.frame;
    return f.actors.find(a=>a.id===f.active).ground;
   },undefined,{timeout:6000});
  }
  await waitY(y);
 }

 async function cross(id,gateX){
  const from=await node();
  const edge=nodes[from].exits.find(e=>e.to===id&&(gateX===undefined||e.x===gateX));
  assert.ok(edge,`No gate ${from} → ${id}`);
  await walk(edge.x);
  await changeHeight(edge.y??480);
  const gateTimeout=edge.windowStart!==undefined?(edge.windowStart+8)*1000:edge.wind?Math.ceil(edge.wind.period*2000):5000;
  await page.waitForFunction(id=>{
   const gate=window.lab.frame.storyNearbyPortal;
   return gate?.to===id&&gate.available;
  },id,{timeout:gateTimeout});
  const mode=edge.boatSeconds?'boat':edge.waterwaySeconds?'waterway':edge.liftSeconds?'lift':edge.phaseSeconds?'phase':nodes[from].swim?'swim':edge.y?'raised':'walk';
  const launchY=edge.animatedLift?(await actor()).y:null;
  await page.keyboard.press('KeyF');
  if(['boat','waterway','lift','phase'].includes(mode)){
   await page.waitForFunction(label=>window.lab.frame.storyLift?.destination===label,edge.rideLabel||nodes[id].name);
   const ride=await page.evaluate(()=>window.lab.frame.storyLift);
   assert.equal(Boolean(ride.boat),mode==='boat');
   assert.equal(Boolean(ride.waterway),mode==='waterway');
   assert.equal(Boolean(ride.phase),mode==='phase');
   assert.equal(Boolean(ride.windLift),Boolean(edge.windLift));
   assert.equal(await node(),from);
   if(edge.animatedLift)await page.waitForFunction(y=>{
    const f=window.lab.frame;
    return f.storyLift&&f.actors.find(a=>a.id===f.active).y!==y;
   },launchY);
  }
  await waitNode(id);
  if(edge.arrivalY)await waitY(edge.arrivalY);
  journeys.push([from,id,mode]);
 }

 async function warp(id){
  await choices.selectOption(id);
  await page.getByRole('button',{name:'ワープする',exact:true}).click();
  await waitNode(id);
 }

 const row=id=>page.locator(`[data-quest="${id}"]`);
 async function accept(id){
  await row(id).getByRole('button',{name:'受注',exact:true}).click();
  await count(id,0);
 }
 async function report(id){
  await row(id).getByRole('button',{name:'報告',exact:true}).click();
  await page.waitForFunction(id=>window.lab.frame.story.quests[id]?.status==='complete',id);
 }

 return {node,actor,journeys,walk,changeHeight,cross,warp,count,waitNode,accept,report,choices,waypointCount};
}

export async function verifySumeruBossGuide(page,arena,approach='sumeru-field'){
 await page.evaluate(()=>document.activeElement.blur());
 await page.keyboard.press('KeyM');
 await page.locator('#worldAtlas').waitFor();
 await page.locator('#atlasRegion').selectOption('region-04');
 await page.waitForFunction(()=>window.lab.frame.worldMap?.region==='region-04');
 await page.locator('#atlasLayer').selectOption('boss');
 await page.locator('#atlasField').selectOption(arena);
 await page.waitForFunction(arena=>window.lab.frame.worldMap?.selected?.id===arena,arena);
 const guide=await page.evaluate(()=>window.lab.frame.worldMap.guide);
 assert.equal(guide.status,'ready');
 assert.deepEqual(guide.stops.map(stop=>[stop.id,stop.mode]),[[approach,'walk'],[arena,'walk']]);
 await page.locator('#atlasClose').click();
 await page.locator('#worldAtlas').waitFor({state:'hidden'});
 return guide.stops.map(stop=>stop.id);
}

export async function stopBetweenFieldMarkers(page,points,halfWidth){
 const target=(points[0]+points[1])/2;
 const gap=await page.evaluate(target=>new Promise((resolve,reject)=>{
  let key;
  const deadline=performance.now()+4000;
  const input=(type,code)=>window.dispatchEvent(new KeyboardEvent(type,{code,bubbles:true,cancelable:true}));
  function move(){
   const {actors:[actor],fieldBoss}=window.lab.frame;
   const dx=target-actor.x,next=Math.abs(dx)<=6?null:dx<0?'KeyA':'KeyD';
   if(performance.now()>deadline){
    if(key)input('keyup',key);
    reject(new Error('Could not stop between the two field markers'));
    return;
   }
   if(key!==next){
    if(key)input('keyup',key);
    if(next)input('keydown',next);
    key=next;
   }
   if(!key&&!actor.walk)resolve({x:actor.x,tick:fieldBoss.tick});
   else requestAnimationFrame(move);
  }
  requestAnimationFrame(move);
 }),target);
 // Field area checks include ten pixels on either side of the actor's center.
 assert.ok(points.every(x=>Math.abs(x-gap.x)>halfWidth+10));
 return gap;
}

export async function captureNumberedFieldWarning(page,{move,before,color,output,count=3}){
 await page.waitForFunction(({move,before,color,count})=>{
  const f=window.lab.frame,b=f.fieldBoss;
  if(b?.move!==move||b.tick>=before||f.draws.filter(d=>d.kind==='text'&&d.color===color).length!==count)return false;
  window.lab.action('pause');
  return true;
 },{move,before,color,count});
 await page.waitForFunction(()=>window.lab.frame.paused);
 const read=()=>page.evaluate(()=>window.lab.frame);
 const original=await read();
 const marks=f=>f.draws.filter(d=>d.kind==='text'&&d.color===color).map(d=>[d.x,d.y,d.text]);
 assert.deepEqual(marks(original).map(d=>d[2]),Array.from({length:count},(_,i)=>String(i+1)));
 const canvas=page.locator('#game'),renderMode=page.locator('#renderMode');
 await canvas.screenshot({path:output+'.png'});
 await renderMode.selectOption('rect');
 await page.waitForFunction(()=>!window.lab.frame.draws.some(d=>d.kind==='boss_sprite'));
 const standard=await read();
 await renderMode.selectOption('h32c16');
 await page.waitForFunction(n=>window.lab.frame.commands<n*.75,standard.commands);
 const light=await read();
 assert.deepEqual([standard.t,light.t,light.fieldBoss.tick],[original.t,original.t,original.fieldBoss.tick]);
 assert.deepEqual(marks(standard),marks(original));
 assert.deepEqual(marks(light),marks(original));
 await canvas.screenshot({path:output+'-light.png'});
 await renderMode.selectOption('sprite');
 await page.waitForFunction(()=>window.lab.frame.draws.some(d=>d.kind==='boss_sprite'));
 await canvas.click();
 await page.keyboard.press('KeyP');
 await page.waitForFunction(()=>!window.lab.frame.paused);
 return {png:original.commands,standard:standard.commands,light:light.commands,warningTick:original.fieldBoss.tick};
}
