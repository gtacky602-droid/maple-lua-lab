// Run the shipped app.js keyboard handlers, then verify that the ordinary frame
// request encodes exactly the controller's intended keys and one-shot actions.
() => {
  const realFetch = window.fetch.bind(window);
  let desired, response;
  const held = new Set();
  const holdKeys = {left:"ArrowLeft",right:"ArrowRight",attack:"KeyJ",up:"ArrowUp",down:"ArrowDown",jump:"Space",interact:"KeyG"};
  const presses = {skill1:"KeyK",skill2:"KeyL",skill3:"KeyI",skill4:"KeyN",light:"KeyQ",dodge:"ShiftLeft",jump:"Space",swap:"KeyE"};
  const emit = (type, code) => window.dispatchEvent(new KeyboardEvent(type,{code,key:code,bubbles:true,cancelable:true}));
  let time = performance.now()+1000;
  window.fetch = async (url, options) => {
    if(!desired || !String(url).endsWith("/api/frame")) return realFetch(url, options);
    const actual=JSON.parse(options.body);
    for(const name of Object.keys(holdKeys)){
      if(Boolean(actual.input[name])!==Boolean(desired.input[name]))throw Error("DOM input mismatch "+name);
    }
    if(JSON.stringify(actual.actions)!==JSON.stringify(desired.actions))throw Error("DOM actions mismatch "+JSON.stringify([actual.actions,desired.actions]));
    actual.session=desired.session;
    actual.steps=desired.steps;
    const r=await realFetch(url,{...options,body:JSON.stringify(actual)});
    response=r.clone();
    return r;
  };
  window.qaKeyFrame=async (url,options)=>{
    desired=JSON.parse(options.body);
    response=null;
    for(const [name,code] of Object.entries(holdKeys)){
      if(held.has(code)&&!desired.input[name]){emit("keyup",code);held.delete(code);}
      if(!held.has(code)&&desired.input[name]){emit("keydown",code);held.add(code);}
    }
    for (const name of desired.actions){
      if(!presses[name])throw Error("Unexpected action "+name);
      emit("keydown",presses[name]);emit("keyup",presses[name]);
    }
    const next=window.qaNextTick;
    if(!next)throw Error("No app animation frame");
    time+=100;await next(time);
    if(!response)throw Error("App did not send an input frame: "+document.querySelector("#status")?.textContent);
    desired=null;return response;
  };
}
