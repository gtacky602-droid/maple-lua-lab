// This route commits to cover after seeing the first floor cue. Only a new visible
// threat can change the selected shelter; losing the cue alone does not recall it.
({original, reaction, lag}) => {
 const buffer=[],steering=[];
 let seen=false,first=null,aim=null,lastFace=-999,jumped=false,lastMove=null;
 return (o,f,tick)=>{
  if(o?.cue && !seen){first={seen:o.tick,decision:tick};seen=true;}
  if(!seen)return {first,active:false};
  const a=f.actors[0].hp>0?f.actors[0]:f.actors[1],w=f.weeklyBoss;
  const side=a.x<480?-1:1,high=a.y<=359&&a.ground;
  const p=side<0?158:802;
  if(o?.move!==lastMove){aim=null;jumped=false;lastMove=o?.move;}
  if(o?.cue && o.move==="WA09" && o.points?.length){
   const lo=high?(side<0?72:752):102,hi=high?(side<0?208:888):858;
   let best=-Infinity;
   for(let x=lo;x<=hi;x+=2){const rank=Math.min(46,...o.points.map(v=>Math.abs(x-v)))-Math.abs(x-a.x)*.035;if(rank>best){best=rank;aim=x;}}
  }
  const to=aim??p;
  const projected=a.x+steering.reduce((n,v)=>n+v,0)*3*3.5;
  const keys={attack:true},acts=[];
  if(Math.abs(projected-to)>11)keys[projected<to?"right":"left"]=true;
  else if((w.x-a.x)*a.dir<0 && tick-lastFace>lag+12){keys[w.x>a.x?"right":"left"]=true;lastFace=tick;}
  if(!(o?.move==="WA08"&&o.lowNear&&!o.highNear)){
   if(!high){keys.jump=true;if(a.ground&&a.y>358)acts.push("jump");}
  } else if(high&&!jumped){acts.push("drop");jumped=true;}
  steering.push(keys.left?-1:keys.right?1:0);while(steering.length>lag/3)steering.shift();
  return {active:true,keys,acts,first};
 };
}
