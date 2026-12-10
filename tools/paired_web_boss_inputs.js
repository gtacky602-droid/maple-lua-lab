async ({options, tape}) => {
  const original = window.fetch;
  const history = [];
  let frame = 0;
  let segment = 0;
  let remaining = tape?.[0]?.[0] ?? 0;
  let redirected = 0;
  let extension = 0;
  let previousState;
  const returnEvidence = [];
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  window.fetch = async function(resource, init) {
    if (resource !== "/api/frame") return original.call(window,resource,init);
    const body = JSON.parse(init.body);
    if (tape && remaining > 0) {
      const [,steps,input,actions] = tape[segment];
      if (body.steps !== steps) throw new Error("Paired API frame length changed");
      if (!same(body.input,input) || !same(body.actions,actions)) redirected++;
      body.input = input;
      body.actions = actions;
      if (--remaining===0) remaining=tape[++segment]?.[0] ?? 0;
    } else if (tape) extension+=body.steps;
    const command=[body.steps,body.input,body.actions];
    const last=history[history.length-1];
    if (last && same(last.slice(1),command)) last[0]++;
    else history.push([1,...command]);
    frame++;
    const response=await original.call(window,resource,{...init,body:JSON.stringify(body)});
    if (options.eventTrace && response.ok) {
      const f=await response.clone().json();
      const state={gameTime:f.t, hp:f.actors.map(actor=>actor.hp), returns:f.returns};
      if (previousState && state.returns > previousState.returns) {
        returnEvidence.push({before:previousState,after:state,events:Object.values(f.events ?? {})});
      }
      previousState=state;
    }
    return response;
  };
  try {
    const attempt=await (DRIVER_PLACEHOLDER)(options);
    return {attempt,tape:history,requests:frame,redirected,extensionTicks:extension,
            ...(options.eventTrace ? {returnEvidence} : {})};
  } finally {
    window.fetch=original;
  }
}
