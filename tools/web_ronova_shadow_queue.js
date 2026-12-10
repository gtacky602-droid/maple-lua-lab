async ({sid,key,x,lag,reaction,judge})=>{
  let revision="",t=0,applied=0,releaseAt=0,pending=null,lastCue=null,maxFound=0;
  const signals=[],moves=[];
  function queue(cue,goal,at,actorX){
    lastCue=cue;
    pending={cue,goal,request:at+reaction,delivery:at+reaction+lag,dir:Math.sign(goal-actorX)};
    if(goal===null)pending.dir=0;
    signals.push({at,cue,goal,request:pending.request,delivery:pending.delivery});
  }
  async function frame(steps){
    const r=await fetch("/api/frame",{method:"POST",headers:{"Content-Type":"application/json","X-Audit-Shadows":"1"},
      body:JSON.stringify({session:sid,steps,input:{left:applied===-1,right:applied===1},storyGraphRevision:revision})});
    if(!r.ok)throw Error("frame "+r.status);
    const f=await r.json();revision=f.revision;return f;
  }
  let f=await frame(0);
  if(f.view.card!==key||f.view.tick!==0)throw Error("fixed scene mismatch");
  let objective=null;
  while(t<=judge+2){
    const v=f.view;
    maxFound=Math.max(maxFound,v.found??0);
    if(key==="RN08"&&v.gate){
      const cue="gate-"+v.gate.x;
      if(lastCue!==cue){objective=v.gate.x;queue(cue,objective,t,f.x);}
    }else if(v.found!=null){
      const live=Object.values(v.shadows??{}).filter(s=>s.y===456).sort((a,b)=>Math.abs(a.x-f.x)-Math.abs(b.x-f.x));
      if(v.found<2&&live.length){
        const cue="floor-"+live[0].id+"-"+v.found;
        if(lastCue!==cue){objective=live[0].x;queue(cue,objective,t,f.x);}
      }else if(v.found>=2&&lastCue!=="both-shadows"){objective=null;queue("both-shadows",null,t,f.x);}
    }
    if(t>=releaseAt)applied=0;
    if(pending&&!pending.planned&&t>=pending.request){
      // Walk a fixed duration, so the release and the press traverse the same queue.
      // Current horizontal speed on the floor is 210 px/s (3.5 px/tick).
      const predicted=Math.max(40,Math.min(920,f.x+3.5*applied*Math.max(0,Math.min(lag,releaseAt-t))));
      pending.dir=pending.goal===null?0:Math.sign(pending.goal-predicted);
      pending.duration=pending.goal===null?0:Math.round(Math.abs(pending.goal-predicted)/3.5);
      pending.planned=true;
    }
    if(pending&&t>=pending.delivery){
      applied=pending.dir;releaseAt=t+pending.duration;
      moves.push({tick:t,direction:applied,cue:pending.cue,x:f.x,releaseRequest:pending.request+pending.duration,releaseDelivered:releaseAt});
      pending=null;
      if(t>=releaseAt)applied=0;
    }
    const authority=Object.values(f.events??{}).find(e=>e.kind.includes("authority_lethal"));
    const cleared=Object.values(f.events??{}).find(e=>e.kind.includes("verdict-safe"));
    // RN06 cancels the looming judgment and enters early recovery once two floor shadows are collected.
    const early=key==="RN06"&&maxFound>=2&&v.card==="RN06"&&v.phase==="recover";
    if(authority||cleared||early||t>=judge+1){
      return {card:key,startX:x,reactionTicks:reaction,queueTicks:lag,found:maxFound,signals,moves,
        finalX:f.x,finalHp:f.hp,finalTick:t,judgment:authority??cleared??(early?{kind:"observed-early-recovery",tick:v.tick}:null),survived:!authority&&(Boolean(cleared)||early)&&f.hp>0};
    }
    const near=objective!=null&&Math.abs(objective-f.x)<48&&applied!==0;
    const boundaries=[judge,judge+1,60,252,612,pending?.request,pending?.delivery,releaseAt].filter(n=>n!=null&&n>t);
    const n=Math.max(1,Math.min(near?1:6,...boundaries.map(n=>n-t)));
    f=await frame(n);t+=n;
  }
  throw Error("No terminal observation");
}
