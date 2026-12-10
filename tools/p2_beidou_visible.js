  const screens=[], observations=[];
  let previousCue=null, destination=null, dashIssued=false, jumpIssued=false, seenAt=0;
  function plan(seen){
    const {actor:a, x, cue}=seen;
    actions=[];
    input={};
    const zone=cue.zones[0];
    const identity=JSON.stringify([a.id,cue.guard,zone??null]);
    if(identity!==previousCue){
      previousCue=identity;
      dashIssued=false;
      jumpIssued=false;
      seenAt=seen.tick;
      destination=null;
      if(zone){
        const [lo,hi]=zone;
        const options=[lo-24,hi+24].filter(v=>v>=58 && v<=902);
        destination=options.sort((u,v)=>Math.abs(a.x-u)-Math.abs(a.x-v))[0];
      }
      observations.push({screen:seen.tick,decision:elapsedTicks,arrival:elapsedTicks+lag,actor:a.id,
        guard:cue.guard,zone:zone??null,destination:destination??null});
    }
    if(cue.guard) return;
    if(zone){
      if(JUMP_LOW && zone[3]-zone[2]<=75 && a.x>=zone[0]-4 && a.x<=zone[1]+4){
        // A low sweep learned from an earlier fight arrived 73 ticks after its outline.
        // Press once from the visible floor, leaving time for the jump to rise.
        if(!jumpIssued && a.ground && elapsedTicks+lag>=seenAt+51){
          actions.push("jump");
          jumpIssued=true;
          observations.push({screen:seen.tick,decision:elapsedTicks,arrival:elapsedTicks+lag,
            actor:a.id,action:"jump",zone,destination});
        }
        input.jump=jumpIssued;
        return;
      }
      if(a.x+12>zone[0] && a.x-12<zone[1] && Number.isFinite(destination)){
        input={left:destination<a.x,right:destination>a.x};
        if(DASH_ALLOWED && !dashIssued && Math.abs(destination-a.x)>65 && (a.cd?.dodge??0)<=0){
          // Turn with an ordinary held direction before using the one-shot dodge.
          if(Math.sign(destination-a.x)===a.dir){
            actions.push("dodge");
            dashIssued=true;
            observations.push({screen:seen.tick,decision:elapsedTicks,arrival:elapsedTicks+lag,
              actor:a.id,action:"dodge",zone,destination});
          }
        }
      }
      return;
    }
    if(!Number.isFinite(x))return;
    // Approach from the side already occupied; attack facing the visible enemy.
    const gap=x-a.x;
    const face=Math.sign(gap)===a.dir || Math.abs(gap)<4;
    input={left:gap<0 && (!face || -gap>54),right:gap>0 && (!face || gap>54),attack:face && Math.abs(gap)<118};
    if(!face || a.id!==1 || elapsedTicks%12!==0)return;
    if((a.cd?.skill2??0)<=0 && Math.abs(gap)<290) actions.push("skill2");
    else if((a.cd?.skill1??0)<=0 && Math.abs(gap)<150) actions.push("skill1");
    else if((a.cd?.light??0)<=0 && Math.abs(gap)<160) actions.push("light");
  }