    // The same Lua draw pass emits these visible rectangles and their public extents.
    const areas = Object.values(v.areas ?? {});
    const body = a.hp > 0 ? a : ally;
    if (!areas.length) {
      warning = null;
    } else if (!warning || warning.move !== current || warning.actor !== body.id) {
      const left = Math.min(...areas.map(z=>z.left)), right = Math.max(...areas.map(z=>z.right));
      const away = timingProfile.policy==="near-edge" ? (body.x-left < right-body.x ? -1 : 1) : (body.x < f.boss.x ? -1 : 1);
      warning = {move:current, actor:body.id, cue:elapsedTicks, due:elapsedTicks+timingProfile.reaction+timingProfile.delay,
                 left,right,x:body.x,direction:away,delivered:null,firstActive:null};
      responseLog.push(warning);
    }
    if(warning && areas.some(z=>z.active) && warning.firstActive===null) warning.firstActive=elapsedTicks;
    if(timingProfile.policy!=="control" && warning && elapsedTicks>=warning.due){
      if(warning.delivered===null) {warning.delivered=elapsedTicks;warning.xAtDelivery=body.x;}
      input={left:warning.direction<0,right:warning.direction>0,attack:true};
      actions=[];
    }
