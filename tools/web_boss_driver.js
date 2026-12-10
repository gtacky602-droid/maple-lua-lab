async ({bossId,kind,node,innerNode=null,entity,skill,gear,party,seed,sid,maxTicks,collectMoths=false,readMechanics=false,compactFrames=false,eventTrace=false,timingProfile=null,decisionTicks=null}) => {
  // Decisions use the same observations that the browser receives. No writes to Lua during a fight.
  let revision = "", seq = 0, elapsedTicks = 0, lastHurt = null, previous = null;
  let move = "unidentified", phase = "", outcome = null, roll = seed, targetX = null;
  let actions = [], input = {}, snapshot = null, lastBossHp = null, start = null, initialReturns = null;
  let warning = null;
  let nextDecisionTick = 0;
  let partnerControlledSamples = 0;
  const responseLog = [];
  const moves = {}, casts = {}, phases = [], outgoing = {}, outgoingHits = {}, hurtEvents = [], mechanicInputs = [];
  let lastObjective = null;
  const parityFrames=[], damageEvents=[], terminalEvents=[];
  async function sha256(value){
    const hash=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(JSON.stringify(value)));
    return [...new Uint8Array(hash)].map(byte=>byte.toString(16).padStart(2,"0")).join("");
  }
  const reactions = {novice:36, regular:18, expert:6};
  const dodgeChance = {novice:0.18, regular:0.6, expert:0.92};
  const random = () => {roll = (roll * 48271) % 2147483647; return roll / 2147483647};
  const metric = key => moves[key] ??= {ticks:0, heroHits:0, allyHits:0, heroDamage:0, allyDamage:0, hurtCount:0, hurtDamage:0};
  function plan(f, boss, a){
    actions = [];
    input = {attack:true};
    const b = f.boss ?? {};
    const critical = boss.crystal ?? boss.weakPoint;
    const x = critical?.x ?? b.x ?? boss.x ?? previous?.x;
    if (Number.isFinite(x)) targetX = x;
    else if (!Number.isFinite(targetX)) targetX = a.x + 130;
    let dest = targetX + (a.x <= targetX ? -38 : 38);
    if (skill !== "novice" && boss.safe?.left != null) dest = (boss.safe.left + boss.safe.right)/2;
    let holdInteract = false;
    if (readMechanics && bossId==="ronova") {
      let x=null, hint=null;
      if (boss.card==="RN05" && boss.tick<=138) {
        const area=Object.values(boss.areas??{}).find(z=>z.judge);
        if (area) {
          const center=(area.left+area.right)/2;
          x=boss.tick<102 ? a.x : center+(center<480?58:-58);
          hint=boss.tick<102?"wait-for-column-lock":"leave-verdict-column";
        }
      } else if (["RN03","RN06","RN08"].includes(boss.card)) {
        const floorShadows=Object.values(boss.shadows??{}).filter(item=>item.y===456)
          .sort((l,r)=>Math.abs(l.x-a.x)-Math.abs(r.x-a.x));
        if (boss.found<2 && floorShadows.length) {x=floorShadows[0].x;hint="collect-floor-shadow";}
        if (boss.card==="RN08" && boss.gate) {x=boss.gate.x;hint="enter-open-gate";}
      }
      if (x!==null) {
        const key=[boss.card,hint,Math.round(x)].join("/");
        if(key!==lastObjective) mechanicInputs.push({tick:elapsedTicks,card:boss.card,cardTick:boss.tick,hint,to:x,from:a.x});
        lastObjective=key;
        input={left:a.x>x+6,right:a.x<x-6,attack:false};
        return;
      }
      lastObjective=null;
    }
    if (readMechanics) {
      if (boss.lampReady || (party==="amber" && boss.aidReady) || boss.falseMoon?.canUse || boss.knave?.canUse) actions.push("encounter_interact");
      if (boss.shouki?.aim?.mine && !boss.shouki.aim.confirmed) actions.push("encounter_confirm");
      else if (boss.shouki?.canAim) actions.push("encounter_interact");
      const units = Object.values(boss.apep?.units ?? {}).filter(e=>!e.guarded && e.hp>0);
      if (boss.apepStage==="defense") {
        const score=e=>Math.abs(a.x-e.x)-(e.role==="burst"?185:e.role==="warden"?95:0);
        units.sort((a,b)=>score(a)-score(b));
        targetX=units[0]?.x ?? 480;
        dest=units.length ? targetX + (a.x<targetX?-32:32) : 480;
      } else if (boss.apepStage==="shelter") {
        const domes=Object.values(boss.apep.domes??{}).sort((l,r)=>Math.abs(a.x-l.x)-Math.abs(a.x-r.x));
        if(domes.length) dest=domes[0].x;
      }
      if (collectMoths && boss.signoraStage==="seal" && boss.seal) {
        const moths = Object.values(boss.seal.moths ?? {}).sort((left,right)=>Math.abs(left.x-a.x)-Math.abs(right.x-a.x));
        const destination = boss.seal.carrying ? boss.x : (moths[0]?.x ?? a.x);
        const delta = destination-a.x, carrying = boss.seal.carrying;
        const hint = carrying ? "spend-moth-at-cocoon" : "collect-crimson-moth";
        if(lastObjective!==hint) mechanicInputs.push({tick:elapsedTicks,hint,to:destination,from:a.x});
        lastObjective=hint;
        const dir = Math.abs(delta)>(carrying?74:8) ? Math.sign(delta) : carrying && a.dir*delta<0 ? Math.sign(delta) : 0;
        input={attack:carrying && Math.abs(delta)<112 && a.dir*delta>=0,left:dir<0,right:dir>0};
        return;
      }
      if (boss.shuttles) {
        const live=Object.values(boss.shuttles).filter(part=>!part.broken);
        const target=boss.stage==="open" ? 480 : live.sort((left,right)=>Math.abs(left.x-a.x)-Math.abs(right.x-a.x))[0]?.x;
        if (target!=null) {targetX=target;dest=target+(a.x<=target?-37:37);}
      }
      const chess=boss.gate;
      if (chess) {
        const pieces=Object.values(chess.bodies??{}).filter(e=>e.damageable).sort((l,r)=>l.hp-r.hp);
        if (pieces.length) {targetX=pieces[0].x; dest=targetX-74;}
        if (chess.card==="WT03") dest=738;
        else if (chess.canFrost && chess.freeze<100) {
          dest=84;
          holdInteract=Boolean(chess.nearFrost && !chess.releaseRequired && !chess.frostReady);
        } else if (chess.run) {
          dest=686;
          if(chess.run.t>=237 && chess.run.t<284 && a.ground) actions.push("jump");
        }
      }
    }
    const dx = dest - a.x;
    input.left = dx < -12 || (Math.abs(dx)<=12 && a.dir>0 && targetX<a.x);
    input.right = dx > 12 || (Math.abs(dx)<=12 && a.dir<0 && targetX>a.x);
    if(holdInteract) {input.interact=true; input.attack=false; return;}
    if (critical?.y < a.y-40 && a.ground) actions.push("jump");
    if (["active","strike","impact","attack","warning","telegraph","warn"].includes(phase.toLowerCase())
       && random() < dodgeChance[skill]) actions.push(a.ground && random()<0.6 ? "jump":"dodge");
    if (skill !== "novice" && Math.abs(targetX-a.x)<155) {
      const choices = ["skill2","skill1","skill3","skill4","light"];
      actions.push(choices[Math.floor(random()*choices.length)]);
    }
  }
  while (true) {
    const steps = previous ? Math.min(timingProfile ? 3 : 6,maxTicks-elapsedTicks) : 0;
    const headers={"Content-Type":"application/json"};
    if(compactFrames){headers["X-Lab-Benchmark"]="projection-v1";headers["X-Lab-Event-After"]=String(seq)}
    const r = await fetch("/api/frame",{method:"POST",headers,
      body:JSON.stringify({session:sid,steps,input,actions,render:"sprite",storyGraphRevision:revision})});
    if (!r.ok) throw new Error("Frame "+r.status+" "+await r.text());
    const f = await r.json();
    revision = f.storyGraphRevision;
    elapsedTicks += steps;
    const a = f.actors[0], ally = f.actors[1];
    const v = (kind==="weekly" ? f.weeklyBoss : f.endgameRun) ?? {};
    if (start===null){
      if(f.story?.node !== node || (kind==="weekly" ? v.id!==bossId : v.status!=="fighting"))
        throw new Error("Arena setup mismatch "+JSON.stringify([f.story?.node,v.id,v.status,bossId]));
      if ((party==="solo") !== (ally.hp===0)) throw new Error("Party setup mismatch");
      start=f.t; initialReturns=f.returns;
      seq=Math.max(0,...Object.values(f.events??[]).map(e=>e.seq));
      snapshot = {node, level:f.progression.level,heroHp:a.hp,allyHp:ally.hp,bossHp:v.hp??f.boss?.hp,keys:Object.keys(v),bossKeys:Object.keys(f.boss??{})};
    }
    const current = v.child || v.card || v.move || v.attack?.id || v.gate?.card || v.knave?.card ||
      v.primal?.card || v.falseMoon?.card || v.heretic?.card || "unidentified";
    const nextPhase = String(v.phase??"");
    if (phase!==nextPhase||move!==current){
      phases.push([elapsedTicks,current,nextPhase]);
    }
    // Six-tick sampling cannot distinguish source cards that switch inside this interval.
    const attribution = previous && previous.move!==current ? "transition-unattributed" : current;
    const m=metric(attribution); m.ticks+=steps;
    const events=Object.values(f.events??{}).filter(e=>e.seq>seq);
    if(eventTrace) parityFrames.push([elapsedTicks,a.hp,ally.hp,v.hp??f.boss?.hp??null,current,nextPhase,
      v.childTick??v.tick??v.moveTick??null,a.x,ally.x]);
    for (const e of events){
      if(e.seq<=seq) continue;
      seq=e.seq;
      if(eventTrace && /authority_lethal|verdict-safe|:failed|:wipe|:down|^return$/.test(e.kind)) terminalEvents.push(e);
      if(e.kind==="hurt"){
        m.hurtCount++;m.hurtDamage+=e.value;
        lastHurt={actor:e.actor,source:e.target,amount:e.value,t:e.t,observedMove:attribution};
        const linked=events.filter(q=>q.t===e.t && q.actor===e.actor && q.target===e.target && q.value===e.value
          && /:(hit|impact|damage)$/.test(q.kind) && /(?:^|:)[A-Z]{2}[0-9]{2}(?=:|$)/.test(q.kind));
        if(e.skill) lastHurt.sourceSkill=e.skill;
        if(linked.length===1) lastHurt.confirmedEncounterEvent=linked[0].kind;
        hurtEvents.push(lastHurt);
      }else if(e.kind.startsWith("cast:")){
        const key=e.actor+"/"+e.kind.slice(5);
        casts[key]=(casts[key]??0)+1;
      }else if(e.kind==="hit"&&(e.actor===1||e.actor===2)){
        const who=e.actor===1?"hero":"ally";
        m[who+"Hits"]++;m[who+"Damage"]+=e.value;
        const bucket=e.actor+"/"+(e.skill??"unattributed")+"/"+e.target;
        outgoing[bucket]=(outgoing[bucket]??0)+e.value;
        outgoingHits[bucket]=(outgoingHits[bucket]??0)+1;
        if(eventTrace) damageEvents.push({seq:e.seq,at:e.t,actor:e.actor,skill:e.skill??null,target:e.target,
          amount:e.value,element:e.element,critical:e.critical,observedBossMove:attribution});
      }
    }
    phase=nextPhase;move=current;
    lastBossHp = v.hp ?? f.boss?.hp ?? lastBossHp;
    if (kind==="weekly" && v.phase==="respawn" || kind==="stygian" && v.status==="clear") outcome="win";
    else if(v.apep?.failed) outcome="loss";
    else if(f.returns>initialReturns || a.hp<=0 && ally.hp<=0 || v.status==="failed") outcome="loss";
    else if(f.story.node!==node && !(f.story.node===innerNode && v.id===bossId)) outcome="departed";
    else if(party==="solo" && ally.hp>0) outcome="solo-ally-revived";
    else if(elapsedTicks>=maxTicks) outcome="timeout";
    if (decisionTicks && a.hp<=0 && ally.hp>0) partnerControlledSamples++;
    if(outcome){
      return {bossId,kind,skill,gear,party,seed,elapsedTicks,outcome,deathCause:outcome==="loss"?(v.lastDown?{reason:"encounter-down",details:v.lastDown,observedMove:current}:v.apep?.failed?{reason:"apep-heart-defense-failed"}:a.hp<=0 && lastHurt?.actor===1 && f.t-lastHurt.t<0.12?lastHurt:{reason:"encounter-failed",lastObservedHurt:lastHurt}):null,
        ...(timingProfile ? {timingProfile,responseLog} : {}),
        ...(decisionTicks ? {decisionTicks,partnerControlledSamples,terminalState:{status:v.status,remaining:v.remaining,phase:v.phase,returns:f.returns,initialReturns}} : {}),
        simulatedSeconds:f.t-start,actorHp:[a.hp,ally.hp],bossHp:lastBossHp,opening:snapshot,moves,phases,casts,outgoing,outgoingHits,hurtEvents,mechanicInputs,
        ...(eventTrace ? {comparedFrames:parityFrames.length,hpMoveTraceSha256:await sha256(parityFrames),
          damageEvents,terminalEvents}: {})};
    }
    previous={move:current,x:f.boss?.x??v.x};
    if (decisionTicks) {
      if (elapsedTicks >= nextDecisionTick) {
        const controlled = a.hp<=0 && ally.hp>0 ? ally : a;
        plan(f,v,controlled);
        nextDecisionTick += decisionTicks;
      } else actions=[];
    } else if(elapsedTicks%reactions[skill]===0) plan(f,v,a); else actions=[];
    if(timingProfile && bossId==="xbalanque"){
      const child = v.child || v.card;
      const clock = v.childTick ?? v.tick;
      if(!["XB01","XB02","XB03"].includes(child) || !Number.isFinite(clock)){
        warning=null;
        continue;
      }
      const identity=[v.card,child,elapsedTicks-clock].join("/");
      if(warning?.identity!==identity && (Object.keys(v.areas??{}).length||Object.keys(v.rays??{}).length)){
        const bx=f.boss?.x??v.x;
        if(!Number.isFinite(bx)) throw new Error("Missing Xbalanque position");
        warning={identity,child,observedAt:elapsedTicks,observedCastTick:clock,
          due:elapsedTicks+timingProfile.reaction+timingProfile.delay,
          goal:bx+(a.x<=bx?48:-48),deliveredAt:null};
        responseLog.push(warning);
      }
      if(warning && warning.identity===identity){
        actions=actions.filter(action=>action!=="jump"&&action!=="dodge");
        if(elapsedTicks>=warning.due){
          if(warning.deliveredAt===null) warning.deliveredAt=elapsedTicks;
          if (Math.abs(a.x-warning.goal)>3){
            input.left=a.x>warning.goal;input.right=a.x<warning.goal;
          }
        }
      }
    }
  }
}
