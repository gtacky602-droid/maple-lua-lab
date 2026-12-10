// Negative controls supply an attack name and impossible hidden target from frame 0.
// Only the actual floor mark is allowed to start cover movement.
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict"),path=require("node:path");
const code=fs.readFileSync(path.join(__dirname,"p2_wolf_human_policy.js"),"utf8");
async function simulate(reaction,lag,mark,hidden){
 let t=-3;const received=[];
 const context={fetch:async(url,request)=>{
  const q=JSON.parse(request.body);t+=3;
  if(q.steps)received.push({tick:t-3,jump:q.input.jump||q.actions.includes("jump")});
  const a={id:1,x:480,y:480,hp:369,atk:126,ground:true,dir:1};
  return {ok:true,json:async()=>({actors:[a,{...a,id:2,hp:342}],story:{node:"test"},progression:{level:24},
   weeklyBoss:{x:530,hp:1000,move:"WA03",tick:t,attack:{left:hidden,right:hidden+100},visible:mark&&t>=30?{kind:"WA03-floor",points:[]}:null}})};
 }};
 const run=vm.runInNewContext("("+code+")",context);
 await run({sid:"x",seed:123,style:"regular",reaction,lag,cap:2});
 return received;
}
(async()=>{
 const retained=vm.runInNewContext("("+fs.readFileSync(path.join(__dirname,"p2_wolf_retained_cover.js"),"utf8")+")")({reaction:24,lag:30});
 const visible={actors:[{id:1,x:480,y:480,hp:369,ground:true,dir:1}],weeklyBoss:{x:530}};
 assert.equal(retained(null,visible,51).active,false);
 assert.equal(retained({tick:30,move:"WA03",cue:"WA03-floor"},visible,54).active,true);
 assert.equal(retained({tick:33,move:null,cue:null},visible,57).active,true);
 const receipt=[];
 for(const r of [15,24])for(const l of [0,15,30]){
  const a=await simulate(r,l,true,1),b=await simulate(r,l,true,840),blank=await simulate(r,l,false,123);
  assert.deepEqual(a,b);
  assert.ok(blank.every(s=>!s.jump));
  const first=a.find(s=>s.jump)?.tick;assert.equal(first,30+r+l);
  receipt.push({reaction:r,lag:l,visibleTick:30,firstDelivered:first,noMarkJumps:0,hiddenTargetInvariant:true});
 }
 console.log(JSON.stringify(receipt,null,2));
})().catch(e=>{console.error(e);process.exitCode=1;});
