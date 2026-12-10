(reaction, lag) => {
  const log = [], history = [];
  let cast = "", first = null, goal = null, jumped = false, lowNear = null, highNear = null, lastFace = -999;
  return {log, apply({w, a, ticks, input, actions}) {
    if (w.move !== cast) {
      cast = w.move; first = null; goal = null; jumped = false; lowNear = null; highNear = null;
    }
    const segments = w.cueDraws ?? [];
    const dots = (color, y) => segments.filter(d => d[4] === color && d[2] === 9 && d[3] === 3 && Math.abs(d[1]-y)<1);
    const floor = a.y > 420, high = a.y <= 359 && a.ground;
    const side = a.x < 480 ? 1 : -1, base = side === 1 ? 158 : 802;
    const projected = a.x + history.reduce((n,v) => n + v, 0) * 6 * 3.5;
    const moveTo = x => {
      delete input.left; delete input.right;
      if (Math.abs(projected - x) > 11) input[projected < x ? "right" : "left"] = true;
    };
    moveTo(base);
    if (!input.left && !input.right && (w.x-a.x)*a.dir<0 && ticks-lastFace>lag+12) {
      input[w.x>a.x ? "right" : "left"] = true; lastFace=ticks;
    }
    let mark = [];
    if (cast === "WA07") mark = dots("#74ddff",478);
    if (cast === "WA03") mark = dots("#74ddff",476);
    if (cast === "WA08") mark = dots("#b9f4d966",452);
    if (cast === "WA09") {
      for (const y of [352.8,476]) {
        const rows=dots("#74ddff",y);
        if (rows.length===12) { mark=rows; break; }
      }
    }
    if (mark.length && first===null) {
      first=ticks;
      if (cast==="WA09") {
        const centres=[0,4,8].map(i=>mark[i][0]+25);
        let best=-Infinity;
        const lo=high?(side===1?72:752):102, hi=high?(side===1?208:888):858;
        for(let x=lo;x<=hi;x+=2){
          const gap=Math.min(...centres.map(c=>Math.abs(c-x)));
          const rank=Math.min(46,gap)-Math.abs(x-a.x)*0.035;
          if(rank>best){best=rank;goal=x;}
        }
      }
      log.push({ticks,move:cast,first:true,x:a.x,y:a.y,marks:mark.length,goal});
    }
    if (cast==="WA08") {
      for (const d of segments) if (d[2]===12 && d[3]===48 && Math.abs(d[0]+6-a.x)<=100) {
        if(d[1]===428 && lowNear===null) lowNear=ticks;
        if(d[1]===331 && highNear===null) highNear=ticks;
      }
    }
    if (first!==null && ticks-first>=reaction) {
      if (cast==="WA09") moveTo(goal);
      if (cast==="WA08" && lowNear!==null && ticks-lowNear>=reaction && (highNear===null || ticks-highNear<reaction)) {
        delete input.jump;
        for(let i=actions.length-1;i>=0;i--) if(actions[i]==="jump") actions.splice(i,1);
        if (!jumped && high) {actions.push("drop");jumped=true;log.push({ticks,move:cast,input:"drop",x:a.x,y:a.y});}
      }
      if (floor && a.ground && !jumped && (cast==="WA07" || cast==="WA03")) {
        if (!actions.includes("jump")) actions.push("jump"); input.jump=true;
        jumped=true;log.push({ticks,move:cast,input:"jump",x:a.x,y:a.y});
      }
    }
    history.push(input.left?-1:input.right?1:0);
    while(history.length>lag/6) history.shift();
  }};
}
