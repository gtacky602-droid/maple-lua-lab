const MAX_BATCHES=64;
const MAX_RUNS=120000;

export function rectBatchCache(){
 let scope=null, count=0;
 const rows=new Map();
 function clear(nextScope=null){
  scope=nextScope;
  rows.clear();
  count=0;
 }
 return {
  request:()=>({rectBatchCache:{scope,known:[...rows.keys()]}}),
  restore(frame){
   const cache=frame.rectBatchCache;
   if(!cache)return frame;
   if(scope!==cache.scope)clear(cache.scope);
   // Resolve the entire frame before evicting anything it still needs.
   const batches=frame.rectBatches.map((batch,index)=>batch??rows.get(cache.ids[index]));
   if(batches.some(batch=>!batch)){
    clear();
    throw Error('矩形データを再取得します。');
   }
   for(const [index,id] of cache.ids.entries()){
    if(!id)continue;
    const batch=batches[index];
    count-=rows.get(id)?.length??0;
    rows.delete(id);
    rows.set(id,batch);
    count+=batch.length;
   }
   while(rows.size>MAX_BATCHES||count>MAX_RUNS){
    const id=rows.keys().next().value;
    count-=rows.get(id).length;
    rows.delete(id);
   }
   frame.rectBatches=batches;
   return frame;
  },
 };
}
