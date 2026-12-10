async ({sid,start,lag,reaction,lock,end})=>{
  let revision="";
  async function next(steps,input={}){
    const response=await fetch("/api/frame",{method:"POST",headers:{"Content-Type":"application/json","X-RN05-Audit":"1"},
      body:JSON.stringify({session:sid,steps,input,storyGraphRevision:revision})});
    if(!response.ok)throw Error("frame "+response.status);
    const f=await response.json();
    revision=f.revision;
    return f;
  }
  let f=await next(0),counter=0;
  const startHp=f.hp;
  if(f.tick!==0||f.card!=="RN05"||!Object.values(f.areas).some(a=>a.judge))throw Error("missing RN05 warning");
  const hint=f.hint;
  while(counter<lock){
    const n=Math.min(lock-counter,6);
    f=await next(n);counter+=n;
  }
  const area=Object.values(f.areas).find(a=>a.judge);
  if(!area||f.tick!==lock)throw Error("missing locked column");
  const center=(area.left+area.right)/2;
  const goal=center+(center<480?58:-58);
  const requested=lock+reaction, delivered=requested+lag;
  let firstMovementTick=null, firstActiveTick=null, lastHp=f.hp, hit=null, requestedObserved=false, appliedObserved=false;
  const trace=[];
  while(counter<end){
    if(counter===requested)requestedObserved=true;
    const apply=counter>=delivered;
    if(counter===delivered)appliedObserved=true;
    const left=apply&&f.x>goal+5, right=apply&&f.x<goal-5;
    const x=f.x;
    f=await next(1,{left,right});counter++;
    if(firstMovementTick===null&&Math.abs(f.x-x)>.01)firstMovementTick=counter;
    if(firstActiveTick===null&&Object.values(f.areas??{}).some(a=>a.active&&a.judge))firstActiveTick=counter;
    hit=Object.values(f.events??[])[0]??null;
    trace.push([counter,Math.round(f.x*100)/100,f.hp,left?-1:right?1:0]);
    if(hit||f.hp<=0)break;
    lastHp=f.hp;
  }
  return {startX:start,reactionTicks:reaction,queueTicks:lag,warningTick:0,initialHint:hint,lockTick:lock,
    lockedColumn:[area.left,area.right],goalX:goal,requestedTick:requested,requestedObserved,
    queuedDeliveryTick:delivered,firstApplicableTickObserved:appliedObserved,firstMovementTick,firstActiveTick,
    authorityEventTick:hit?.tick??null,survived:!hit&&f.hp>0,startHp,endHp:f.hp,lastStandingHp:lastHp,
    endTick:counter,traceColumns:["cardTick","actorX","actorHP","horizontalInput"],trace};
}
