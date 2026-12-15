import {readFileSync} from 'node:fs';import {pathToFileURL} from 'node:url';import path from 'node:path';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';
const imp=name=>import(pathToFileURL(path.join(process.argv[2],'dist/src/injector',name+'.js')));
const {loadGiaGraph}=await imp('node_graph'),{loadGiaProto}=await imp('proto');
const {rootMessage,nodeGraphMessage}=loadGiaProto();
const gia=readFileSync('out/src/RouteQA.gia');
const o=loadGiaGraph(gia,rootMessage,nodeGraphMessage,1073741826);
const graph=JSON.parse(JSON.stringify(o)),nodes=new Map(graph.nodes.map(n=>[n.nodeIndex,n]));
const sha=b=>createHash('sha256').update(b).digest('hex');
assert.equal(graph.name,'_GSTS_MapleIsolatedOwnerRouteQA');
const state=()=>Object.fromEntries(graph.graphValues.map(x=>[x.name,x.values.bInt.val]));
assert.deepEqual(state(),{mode:0,owned:0});
const A={guid:91},B={guid:92},pair=[A,B],world=new Set(pair);
const log=[],listeners=new Map(),sent=[];
function subscribe(p){assert(!listeners.has(p));let open=true;const recv=edge=>{if(open)log.push([p.guid,edge])};listeners.set(p,recv);return ()=>{open=false;listeners.delete(p)}}
const closeA=subscribe(A),closeB=subscribe(B);
function emit(self,s,event,who,guid){
 const local=new Map(),ops=[];
 function read(p){
  if(p.connects?.length){assert.equal(p.connects.length,1);const c=p.connects[0];assert.equal(c.connect.kind,'OutParam');return value(nodes.get(c.id),c.connect.index)}
  const v=p.value.bConcreteValue?.value||p.value;
  if(v.bInt)return v.bInt.val;
  if(v.bFloat)return v.bFloat.val;
  if(v.bEnum)return !!v.bEnum.val;
  if(v.bString)return v.bString.val;
  throw Error(JSON.stringify(v))
 }
 function args(n){return n.pins.filter(p=>['ClientExecNode','InParam'].includes(p.i1.kind)).map(read)}
 function value(n,i){
  const op=n.genericId.nodeId;
  if(op===event)return [who,guid][i];
  if(op===18)return i===0?n.nodeIndex:local.get(n.nodeIndex);
  const [x,y]=args(n);
  switch(op){case 73:return self;case 76:return x.guid;case 507:return world.has(x);case 14:return x===y;case 226:return x&&y;case 337:return s[x];default:throw Error('unhandled data node '+op)}
 }
 let n=graph.nodes.find(n=>n.genericId.nodeId===event),steps=0;
 while(n){
  assert(++steps<24);
  const a=args(n),[x,y,z]=a;let branch=0;
  switch(n.genericId.nodeId){
   case 289:case 284: break;
   case 19:local.set(x,y);break;
   case 2:branch=x?0:1;break;
   case 597:assert.equal(x,self);assert.deepEqual(a.slice(1),[10065,0,76,50,true,0,1,false]);ops.push('configure');break;
   case 595:assert.equal(x,self);ops.push(y?'start':'pause');break;
   case 323:assert.equal(x,'owned');assert.equal(z,false);s[x]=y;ops.push('own'+y);break;
   case 300000:assert.equal(x,'client:Maple_IsolatedOwnerRouteQA');assert.equal(y,self);assert.equal(z,s.owned);
    sent.push([y.guid,z]);listeners.get(y)?.(z);ops.push('receipt'+z);break;
   default:throw Error('unhandled flow node '+n.genericId.nodeId)
  }
  const c=n.pins.find(p=>p.i1.kind==='OutFlow'&&p.i1.index===branch)?.connects?.[0];if(c)assert.equal(c.connect.kind,'InFlow');n=c?nodes.get(c.id):null;
 }
 return ops.join('/')
}
const start='configure/start/own1/receipt1',stop='pause/own0/receipt0',cleanup='own0';
let checks=0;
for (const self of pair)for(const who of pair)for(const guid of [91,92,0])for(const present of [false,true])for(const mode of [0,1,2,3])for(const owned of [0,1])for(const evt of [289,284]){
 const s={mode,owned}; if(!present)world.delete(who);
 const match=who===self&&(evt===284||guid===who.guid);
 let expected='';
 if(match){
  if(present){
   if(evt===289&&mode===1&&!owned)expected=start;
   else if(owned&&(evt===284||mode===2))expected=stop;
  } else if(owned&&(evt===284||mode===2)){
   expected=cleanup;
  }
 }
 const prior=log.length;assert.equal(emit(self,s,evt,who,guid),expected);
 assert.equal(s.owned,expected?1-owned:owned);
 const expectLog=(expected===start||expected===stop)?1:0;
 assert.equal(log.length,prior+expectLog);
 if(expectLog)assert.deepEqual(log.at(-1),[who.guid,s.owned]);checks++;world.add(who)
}
assert.deepEqual(log,sent);sent.length=log.length=0;
// 2-player sequence + off-field cleanup + clean re-entry
const states=pair.map(()=>state());
function fan(evt,who,guid=who.guid){return pair.map((p,i)=>emit(p,states[i],evt,who,guid))}
for(const s of states)s.mode=1;
assert.deepEqual(fan(289,A),[start,'']);assert.deepEqual(fan(289,B),['',start]);
// A leaves field while owning BGM, wipe fires -> A's owned cleared silently without touching B
world.delete(A);
assert.deepEqual(fan(284,A),[cleanup,'']);
assert.deepEqual(states.map(s=>s.owned),[0,1]);
// A re-enters field -> can cleanly start BGM again!
world.add(A);
assert.deepEqual(fan(289,A),[start,'']);
assert.deepEqual(states.map(s=>s.owned),[1,1]);
// Stop both cleanly
states[0].mode=2;states[1].mode=2;
assert.deepEqual(fan(289,A),[stop,'']);assert.deepEqual(fan(289,B),['',stop]);
closeA();closeB();
assert.equal(listeners.size,0);
assert.deepEqual(states.map(s=>s.owned),[0,0]);
console.log(JSON.stringify({scope:'offline decoded GIA v2; synthetic events + off-field cleanup + re-entry',sha256:sha(gia),size:gia.length,nodes:nodes.size,checks,delivered:log,listeners:listeners.size,finalOwned:states.map(s=>s.owned),offFieldNeedsHostCleanup:false,reentryAfterOffFieldVerified:true},null,2))
