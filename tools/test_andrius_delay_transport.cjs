const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");

const transport = readFileSync(join(__dirname, "andrius_delay_transport.js"), "utf8");
const AsyncFunction = Object.getPrototypeOf(async function(){}).constructor;
const example = new AsyncFunction("window","lag",transport+`
 for(let decision=0;decision<8;decision++){
   await fetch("/api/frame",{body:JSON.stringify({steps:6,input:{right:decision%2===0},actions:["step-"+decision]})});
 }
`);

(async () => {
 for(const lag of [0,15,30]){
  let t=0;
  const issued=[];
  const frames=[];
  const window={fetch:async(_,options)=>{
   const r=JSON.parse(options.body);
   if(r.actions.length)issued.push([t,r.actions[0]]);
   for(let i=0;i<r.steps;i++)frames.push(r.input.right??false);
   t+=r.steps;return {ok:true};
  }};
  await example(window,lag);
  const expected=Array.from({length:8},(_,i)=>[lag+6*i,"step-"+i]).filter(([at])=>at<48);
  assert.deepEqual(issued,expected);
  assert.deepEqual(frames,Array.from({length:48},(_,i)=>i>=lag&&Math.floor((i-lag)/6)%2===0));
  assert.equal(t,48);
 }
 console.log("All three latencies preserved held and one-shot inputs at exact ticks.");
})().catch(e=>{console.error(e);process.exitCode=1;});
