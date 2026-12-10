// Preserve the real page renderer. Only fill the same frame input fields that
// its keyboard handlers produce, including the ordinary six-tick batch limit.
const originalFetch = window.fetch.bind(window);
const gates = {
  "mond-town": ["mond-road",1380,480],
  "mond-road": ["mond-hill",270,350],
  "mond-hill": ["mond-watchtower",1160,377],
};
const log = window.chapterLog = {route:[],samples:[],inputs:{},done:false};
let init = false, previous = null, start = null, lastSample = -1, upgraded = false;
window.fetch = async function(resource, options) {
  if (!String(resource).endsWith("/api/frame") || !options?.body) return originalFetch(resource, options);
  const req = JSON.parse(options.body);
  if (!init) {
    req.restore = window.chapterFixture;
    req.steps = 0;
    init = true;
  } else if (previous) {
    const f = previous, actor = f.actors[f.active-1], node = f.story?.node;
    req.steps = log.done ? 0 : 6;
    req.input = {}; req.actions = [];
    if (node === "mond-town" && !upgraded) {
      req.actions.push(...Array(4).fill("weapon_upgrade:SW01")); upgraded = true;
    }
    if (gates[node] && !log.done) {
      const [to,x,y] = gates[node];
      if (Math.abs(actor.x-x)>8) req.input[actor.x<x?"right":"left"] = true;
      else if (Math.abs(actor.y-y)<11 && actor.ground) req.actions.push("story_portal:"+to);
      else {
        if (actor.ground) req.actions.push(actor.y>y?"jump":"drop");
        req.input.jump = actor.y>y;
      }
      req.input.attack = true;
    } else if (node==="mond-watchtower" && !log.done) {
      // A visible floor landmark (x720) is 80–120 pixels from the patrol.
      if (actor.x<717) req.input.right = true;
      if (actor.x>723) req.input.left = true;
      req.input.attack = true;
      if (actor.x>670) req.actions.push("skill2","skill1");
    }
    for (const key of [...req.actions,...Object.keys(req.input).filter(k=>req.input[k])])
      log.inputs[key] = (log.inputs[key]||0)+1;
  }
  const response=await originalFetch(resource,{...options,body:JSON.stringify(req)});
  try {
    const f=await response.clone().json();
    if (!f.actors) {log.error=f; return response;}
    previous=f;
    const node=f.story?.node;
    if (node && log.route.at(-1)!==node) log.route.push(node);
    const h=f.actors[f.active-1];
    log.last={node,x:h.x,y:h.y,hp:h.hp,t:f.t,notice:f.storyNotice};
    if (node==="mond-watchtower" && f.storyElite && !log.entry) {
      start=f.t;log.entry={...f.storyElite,t:f.t,level:f.progression.level,
        party:f.actors.map(a=>({atk:a.atk,hp:a.hp,maxhp:a.maxhp})),location:f.location};
    }
    if (log.entry && !log.done) {
      const age=f.t-start, bucket=Math.floor(age/10);
      if (bucket>lastSample) {lastSample=bucket;log.samples.push({seconds:age,hp:h.hp,x:h.x,y:h.y,bossHp:f.storyElite?.hp??null});}
      if (!f.storyElite || f.storyElite.hp<=0 || f.returns || node!=="mond-watchtower" || age>600) {
        log.done=true;log.result={seconds:age,returns:f.returns,node,remainingBossHp:f.storyElite?.hp??null,
          quest:f.story?.quests?.["mond-watchtower-clear"],partyHp:f.actors.map(a=>a.hp),events:f.events?.slice(-6)};
      }
    }
  } catch(e) {log.error=String(e);}
  return response;
};
