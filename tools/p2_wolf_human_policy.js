// Input depends on delayed, publicly drawn cues and the party and boss positions.
async ({sid,seed,style,reaction,lag,cap}) => {
 let tick=0,seq=0,first=null,lastLight=-1000,goal=null,mark=null,previous=null;
 const queue=[],observations=[],stats={},damage={},taken=[],milestones={},cues=[],usage={};
 let input={},actions=[],steer=[],active=false;
 const decide=(obs,f)=>{
  const a=f.actors[0].hp>0?f.actors[0]:f.actors[1],w=f.weeklyBoss;
  let desired=w.x-a.x>=0?w.x-38:w.x+38;
  let keys={attack:true},acts=[];
  const source=obs?.cue;
  if(source){
   if(mark!==source){
    cues.push({seen:obs.tick,decided:tick,move:obs.move,cue:source});
    mark=source;
   }
   active=true;
   if(obs.move==="WA09" && obs.points.length) {
    const high=a.y<395,positions=high?(a.x<480?[96,134,170,200]:[760,798,834,864]):[120,225,345,480,620,740,840];
    const safe=positions.filter(x=>obs.points.every(p=>Math.abs(x-p)>42));
    goal=safe.sort((x,y)=>Math.abs(x-a.x)-Math.abs(y-a.x))[0]??(a.x<480?158:802);
   }else{
    goal=a.x<480?158:802;
   }
  } else {mark=null;active=false;}
  const high=a.y<=360 && a.ground;
  const stay=style==="expert" && high && goal!==null && Math.abs(w.x-a.x)<=150;
  if(active||stay) {
   desired=goal;
   if(!high && obs.move!=="WA09"){
    keys.jump=true;
    if(a.ground)acts.push("jump");
   }
   if(active&&obs.move==="WA08" && high && obs.lowNear && !obs.highNear){acts.push("drop");delete keys.jump;}
   if(active&&obs.move==="WA09" && high && !stay) { /* keep the selected gap on the ledge */ }
  } else if(high && Math.abs(w.x-a.x)>130 && !source){acts.push("drop");}
  const pending=style==="expert"?steer.reduce((a,b)=>a+b,0)*3*3.5:0;
  const x=a.x+pending;
  if(Math.abs(x-desired)>10)keys[x<desired?"right":"left"]=true;
  else if((w.x-a.x)*a.dir<0)keys[w.x>a.x?"right":"left"]=true;
  if(a.id===1 && Math.abs(w.x-a.x)<140 && tick-lastLight>=60){acts.push("light");lastLight=tick;}
  if(a.id===2 && a.lock<=0){if(!a.cd?.skill4)acts.push("skill4");else if(!a.cd?.skill2)acts.push("skill2");}
  if(style==="expert" && active && !high && a.ground && (obs.move==="WA03"||obs.move==="WA07") && !acts.includes("jump"))acts.push("jump");
  steer.push(keys.left?-1:keys.right?1:0);while(steer.length>lag/3)steer.shift();
  for(const key of [high?"upper":"ground",source?"cue":"clear",stay?"heldUpper":"other"])usage[key]=(usage[key]??0)+1;
  return {keys,acts};
 };
 while(true){
  const resp=await fetch("/api/frame",{method:"POST",headers:{"Content-Type":"application/json","X-Lab-Benchmark":"projection-v1","X-Lab-Event-After":String(seq)},body:JSON.stringify({session:sid,steps:first?3:0,input,actions,render:"sprite"})});
  if(!resp.ok)throw Error("frame "+resp.status);
  const f=await resp.json(),w=f.weeklyBoss;
  if(first)tick+=3;else first={hp:w.hp,actors:f.actors.map(a=>[a.atk,a.hp]),level:f.progression.level,node:f.story.node};
  let kill=false;
  for(const e of Object.values(f.events??{})){
   seq=Math.max(seq,e.seq);
   if(e.kind==="hurt")taken.push({t:e.t,source:e.skill,actor:e.actor,v:e.value});
   if(e.kind==="kill"&&e.target===29020101)kill=true;
   if(e.kind==="hit"&&e.target===29020101){const key=e.actor+"/"+e.skill;damage[key]=(damage[key]??0)+e.value;}
  }
  for(const p of [75,50,25])if(milestones[p]===undefined&&w.hp<=first.hp*p/100)milestones[p]=tick;
  const end=kill||w.hp===0?"win":f.actors.every(a=>a.hp<=0)||w.status==="failed"?"loss":tick>=cap*60?"censored":null;
  if(end)return {seed,style,reaction,lag,first,end,tick,bossHP:w.hp,party:f.actors.map(a=>a.hp),cause:end==="loss"?taken.at(-1)?.source:null,damage,taken,milestones,cues,usage};
  const cue=w.visible;
  observations.push({tick,move:w.move,cue:cue?.kind,points:cue?.points??[],lowNear:cue?.lowNear,highNear:cue?.highNear});
  while(observations.length && observations[0].tick<=tick-reaction)previous=observations.shift();
  queue.push({at:tick+lag,...decide(previous,f)});
  actions=[];if(queue.length&&queue[0].at===tick){const v=queue.shift();input=v.keys;actions=v.acts;}
 }
}
