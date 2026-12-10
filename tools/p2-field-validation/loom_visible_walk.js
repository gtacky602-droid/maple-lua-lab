    if (timingProfile && bossId==="original-twin-shuttle-loom") {
      const actor=a.hp>0?a:ally;
      const seen=new Set();
      const visible=Object.values(v.zones??{});
      for (const z of visible) {
        const identity=[v.move,z.left,z.right,z.top,z.bottom].join('/');
        seen.add(identity);
        if(!loomCues.has(identity)){
          const record={move:v.move,side:[z.left,z.right,z.top,z.bottom],show:elapsedTicks,
              due:elapsedTicks+timingProfile.reaction+timingProfile.delay,firstActive:null,
              firstInput:null,firstSafe:null,firstUnsafe:null,action:null,clear:null,id:actor.id??null};
          loomCues.set(identity,record);responseLog.push(record);
        }
        const record=loomCues.get(identity);
        if(z.active && record.firstActive===null) record.firstActive=elapsedTicks;
      }
      for(const [id,r] of loomCues){
        if(!seen.has(id)){r.clear=elapsedTicks;loomCues.delete(id);}
      }
      const targetParts=Object.values(v.shuttles??{}).filter(p=>!p.broken && p.hp>0);
      const hasCore=v.stage==='open';
      const nearest=targetParts.sort((p,q)=>Math.abs(p.x-actor.x)-Math.abs(q.x-actor.x))[0];
      const aim=hasCore?480:nearest?.x;
      const objective=hasCore?'core':nearest?.id??(aim<480?'leftShuttle':'rightShuttle');
      if(loomObjective!==objective){
        loomObjective=objective;loomTargets.push([elapsedTicks,objective,actor.x,aim]);
      }
      // Movement is driven only by visible borders and the actor's feet. Check
      // a short distance in front to keep an attack plan from walking into a tell.
      const dx=input.left?-1:input.right?1:0;
      const threats=[];
      for(const r of loomCues.values()){
        const [l,h,top,bottom]=r.side;
        const near=(x)=>x>=l-12 && x<=h+12 && actor.y>top && actor.y-50<bottom;
        const contact=near(actor.x);
        if(contact && r.firstUnsafe===null)r.firstUnsafe=elapsedTicks;
        if(!contact && r.firstInput!==null && r.firstSafe===null)r.firstSafe=elapsedTicks;
        if(elapsedTicks>=r.due && (contact || near(actor.x+dx*15)))threats.push(r);
      }
      if(threats.length){
        const r=threats[0], [l,h,top,bottom]=r.side;
        const exits=[l-26,h+26].filter(x=>x>=24&&x<=936);
        exits.sort((p,q)=>Math.abs(p-actor.x)-Math.abs(q-actor.x));
        const goal=exits[0];
        const jump=top>=420 && actor.ground && Math.abs(goal-actor.x)>62;
        const action=jump?'jump':goal<actor.x?'left':'right';
        input={attack:false,left:!jump&&goal<actor.x,right:!jump&&goal>actor.x};
        actions=jump?['jump']:[];
        if(r.firstInput===null){r.firstInput=elapsedTicks;r.action=action;r.from=[actor.x,actor.y];}
      }
    }
