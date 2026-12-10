async ({sid,seed,policy})=>{
 let ticks=0,seq=0,revision="",actions=[],input={},first=null,hp=null,lastStage=null,lastLight=-9999;
 const milestones={},log=[],damage={},taken=[],commands={},phases=[],heights={};
 while(true){
  const steps=first?6:0;
  const resp=await fetch("/api/frame",{method:"POST",headers:{"Content-Type":"application/json","X-Lab-Benchmark":"projection-v1","X-Lab-Event-After":String(seq)},body:JSON.stringify({session:sid,steps,input,actions,render:"sprite",storyGraphRevision:revision})});
  if(!resp.ok)throw Error("HTTP "+resp.status);
  const f=await resp.json();revision=f.storyGraphRevision;ticks+=steps;
  const w=f.weeklyBoss,actors=f.actors;
  if(!first)first={hp:w.hp,stats:actors.map(a=>[a.atk,a.hp]),node:f.story.node,level:f.progression.level};
  const a=actors[0].hp>0?actors[0]:actors[1],stage=w.stage??w.phase;
  if(stage!==lastStage){phases.push({ticks,stage});lastStage=stage;}
  let won=false;
  for(const e of Object.values(f.events??{})){
   seq=Math.max(seq,e.seq);
   if(e.kind==="hit"&&e.target===29020101){const k=e.actor+"/"+e.skill;damage[k]=(damage[k]??0)+e.value;}
   if(e.kind==="hurt")taken.push({t:e.t,actor:e.actor,source:e.skill,damage:e.value});
   if(e.kind==="kill"&&e.target===29020101)won=true;
  }
  hp=w.hp??hp;
  for(const pct of [75,50,25])if(milestones[pct]===undefined&&hp<=first.hp*pct/100)milestones[pct]=ticks;
  if(ticks%600===0)log.push({ticks,hp,move:w.move,actor:a.id,x:a.x,y:a.y,party:actors.map(a=>a.hp)});
  const end=won||hp===0?"win":actors.every(a=>a.hp<=0)||w.status==="failed"||f.returns?"loss":ticks>=36000?"timeout":null;
  if(end)return {seed,policy,first,end,ticks,remaining:hp,milestones,log,phases,damage,taken,commands,heights,dps:Object.values(damage).reduce((a,b)=>a+b,0)/(ticks/60)};
  actions=[];input={attack:true};
  const cast=k=>{actions.push(k);commands[k]=(commands[k]??0)+1;};
  const high=a.y<=358&&a.ground;
  let center=a.x<480?162:798;
  if(policy==="platform-markers"){
   if(w.move==="WA09"&&w.attack?.points&&w.attack.floorY<400){
    const markers=Object.values(w.attack.points);
    const start=a.x<480?98:762,stop=a.x<480?198:862;
    let best=-Infinity;
    for(let x=start;x<=stop;x+=2){
     const gap=Math.min(...markers.map(p=>Math.abs(x-p)));
     if(gap>best){best=gap;center=x;}
    }
   }
   if(w.move==="WA08"&&w.attack?.startX!=null&&w.tick>=168&&w.tick<186&&high){
    cast("jump");input.jump=true;
   }
  }
  if(Math.abs(a.x-center)>13)input[a.x<center?"right":"left"]=true;
  else if((w.x-a.x)*a.dir<0)input[w.x>a.x?"right":"left"]=true;
  if(!high){input.jump=true;if(a.ground&&a.y>358)cast("jump");}
  if(a.id===1&&Math.abs(w.x-a.x)<140&&ticks-lastLight>=60){cast("light");lastLight=ticks;}
  if(a.id===2&&a.lock<=0){
   if(!a.cd?.skill4)cast("skill4");
   else if(!a.cd?.skill2)cast("skill2");
  }
  const key=high?"platformSamples":"otherSamples";heights[key]=(heights[key]??0)+1;
 }
}
