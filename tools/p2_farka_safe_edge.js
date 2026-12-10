// The displayed edge and the controlled actor come from the same delayed frame.
      const low=Math.min(...areas.map(z=>z.left));
      const high=Math.max(...areas.map(z=>z.right));
      const edge=warning.direction<0 ? low-16 : high+16;
      const cleared=warning.direction<0 ? body.x<=edge : body.x>=edge;
      const lateral=cleared ? 0 : warning.direction;
      if (!warning.edgeChanges) warning.edgeChanges=[];
      if (!warning.edgeChanges.length || warning.edgeChanges.at(-1).lateral!==lateral)
        warning.edgeChanges.push({seen:seen.tick,decision:elapsedTicks,arrives:elapsedTicks+lag,
                                  x:body.x,edge,lateral});
      if (warning.firstDirection==null) warning.firstDirection=lateral;
      input={left:lateral<0,right:lateral>0,attack:true};