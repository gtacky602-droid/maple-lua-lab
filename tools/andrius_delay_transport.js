// The unchanged controller observes every six ticks. Split only the HTTP steps
// that cross a queued input delivery, so a 15-tick lag remains exactly 15 ticks.
const queue=[];
let now=0, held={}, deliveries=0, deliveredActions=0;
const fetch=async (url,options)=>{
 const req=JSON.parse(options.body);
 if(!req.steps)return window.fetch(url,options);
 queue.push({at:now+lag,submitted:now,input:req.input,actions:req.actions});
 const end=now+req.steps;
 let response;
 while(now<end){
  let actions=[];
  if(queue.length&&queue[0].at===now){
   const command=queue.shift();
   if(now-command.submitted!==lag)throw Error("Input delivery drift");
   held=command.input;actions=command.actions;deliveries++;deliveredActions+=actions.length;
  }
  const next=Math.min(end,queue.length?queue[0].at:end);
  if(next<=now)throw Error("Invalid input queue boundary");
  const part={...req,steps:next-now,input:held,actions};
  response=await window.fetch(url,{...options,body:JSON.stringify(part)});
  if(!response.ok)throw Error("Frame "+response.status);
  now=next;
 }
 return response;
};
