// Only the displayed frame whose reaction delay has elapsed can produce input.
    screens.push({tick:elapsedTicks, frame:f, view:v});
    while (screens.length>1 && screens[1].tick <= elapsedTicks-reaction) screens.shift();
    const seen=screens[0];
    actions=[];
    if (seen.tick+reaction>elapsedTicks) {input={};continue;}
    const view=seen.view, frame=seen.frame;
    const body=frame.actors[0].hp>0 ? frame.actors[0] : frame.actors[1];
    const activeAreas=Object.values(view.areas??{});
    const forecast=view.crossPreview??view.slashPreview;
    const useForecast=Boolean(forecast && !activeAreas.some(z=>z.active));
    const areas=useForecast ? [forecast] : activeAreas;
    const card=useForecast ? (view.crossPreview ? "FK04" : "FK01") : (view.child??view.card);
    const nextIdentity=areas.length ? [card,body.id].join("/") : null;
    const fresh=nextIdentity!==warning?.identity;
    if (areas.length) {
      if (fresh) {
        const left=Math.min(...areas.map(z=>z.left));
        const right=Math.max(...areas.map(z=>z.right));
        const away=body.x-left < right-body.x ? -1 : 1;
        warning={identity:nextIdentity,move:card,actor:body.id,forecast:useForecast,
                 cue:seen.tick,decision:elapsedTicks,due:elapsedTicks+lag,left,right,x:body.x,
                 direction:away,delivered:null,firstActive:null};
        responseLog.push(warning);
      }
      input={left:warning.direction<0,right:warning.direction>0,attack:true};
    } else {
      if (warning) releases.push({seen:seen.tick,decision:elapsedTicks,arrives:elapsedTicks+lag,move:warning.move});
      const justReleased=Boolean(warning);
      warning=null;
      if (justReleased || elapsedTicks>=nextPlan) {
        plan(frame,view,body);
        nextPlan=elapsedTicks+interval;
        plans.push({seen:seen.tick,decision:elapsedTicks,arrives:elapsedTicks+lag,actor:body.id,
                    pos:body.x,target:frame.boss?.x,keys:{...input},actions:[...actions]});
      }
    }
