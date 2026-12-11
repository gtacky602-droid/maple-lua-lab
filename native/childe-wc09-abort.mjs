import assert from 'node:assert/strict';

// Childe WC09 short-lane abort (main 110fc5a0, ad3fd744, #507 cb7a32f6).
// When corner clamping leaves less than 1.2U (106px) of lane, the run is dropped:
// no lane shape, no hit, no body travel. A run dropped at its own LOCK (not the t96/t192
// tracking pass) cancels the cast into its recovery; the label then reads 反撃の隙
// (落撃中止 stays WC10-only). The packed module keeps readable names here.
export function installChildeWc09Abort(source){
 const begin='modules["weekly-childe"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 assert(!s.includes('aborted'),'already installed');
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once("  elseif c.id=='WC09' then\n   local goal=clamp(c.origin+c.dir*245,94,866)\n   c.segments[lockIndex]={start=c.origin,finish=goal}\n",
  "  elseif c.id=='WC09' then\n   local goal=clamp(c.origin+c.dir*245,94,866)\n"
  +"   if math.abs(goal-c.origin)<106 then\n"
  +"    c.segments[lockIndex]={start=c.origin,finish=c.origin,aborted=true}\n"
  +"    if not tracking then\n"
  +"     c.aborted=true;c.cancelled=true;c.recovery=c.tick;c.total=c.tick+(c.move.total-c.move.recovery)\n"
  +"    end\n"
  +"   else\n"
  +"    c.segments[lockIndex]={start=c.origin,finish=goal}\n"
  +"   end\n");
 once("  elseif id=='WC09' then local p=c.segments[index];return p and lane(c,p.start,p.finish)\n",
  "  elseif id=='WC09' then local p=c.segments[index];return p and not p.aborted and lane(c,p.start,p.finish) or nil\n");
 once("     if id=='WC09' then\n      local p=c.segments[i];local q=(t-window[1]+1)/(window[2]-window[1])\n      local x=mix(p.start,p.finish,q)\n      shape=lane(c,e.x,x);body(e,x,c.floor)\n",
  "     if id=='WC09' then\n      local p=c.segments[i]\n      if p and p.aborted then\n       shape=nil\n      else\n"
  +"       local q=(t-window[1]+1)/(window[2]-window[1])\n       local x=mix(p.start,p.finish,q)\n       shape=lane(c,e.x,x);body(e,x,c.floor)\n      end\n");
 once("(c.cancelled and '落撃中止・反撃の隙' or","(c.cancelled and c.id=='WC10' and '落撃中止・反撃の隙' or");
 return source.slice(0,low)+s+source.slice(high);
}
