import assert from 'node:assert/strict';

// Dvalin break tail (main f55ccf69 tail part, ad3fd744, #507 cb7a32f6).
// When guard reaches 0 outside the crystal window, live projectiles, unfinished bolts and the
// stopped breath beam (or the cast centre when nothing was out) stay as a 12-tick shrinking
// mark that never damages; cleanup clears it. The staged second cycle of f55ccf69 is a
// separate feature and is not installed here.
// Packed names used below: z=dragon, L=removeParts, Y=nextCast, M=updateParts, O=rect, l=layer, R=teal.
export function installDvalinBreakTail(source){
 const begin='modules["weekly-dvalin"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 assert(!s.includes('breakTail'),'already installed');
 for(const known of [
  "local R,X,S,ink='#51ddda','#e3ffff','#c775f1','#223554'\n",
  'local function O(f,x,y,w,h,at)f.draws[#f.draws+1]={kind=\'rect\',x=x,y=y,w=w,h=h,color=at}end\n'
 ]) assert.equal(s.split(known).length,2,known);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('function z.cleanup(s,w,spec)\nL(s);w.projectiles={};w.hazard=nil;w.cast=nil\n',
  'function z.cleanup(s,w,spec)\nL(s);w.projectiles={};w.hazard=nil;w.cast=nil;w.breakTail=nil\n');
 once("if w.phase=='notice'then w.notice=w.notice-n;if w.notice<=0 then w.phase='combat'end;return end\nif not w.cast then Y(s,w,spec)end\n",
  "if w.phase=='notice'then w.notice=w.notice-n;if w.notice<=0 then w.phase='combat'end;return end\n"
  +"if w.breakTail then w.breakTail.ticks=w.breakTail.ticks-n;if w.breakTail.ticks<=0 then w.breakTail=nil end end\n"
  +"if not w.cast then Y(s,w,spec)end\n");
 once("if w.guard<=0 and w.cast.move.kind~='exposure'then\nw.projectiles={};w.breaks=w.breaks+1\n",
  "if w.guard<=0 and w.cast.move.kind~='exposure'then\n"
  +"local tail={}\n"
  +"for _,p in ipairs(w.projectiles)do tail[#tail+1]={x=p.x,y=p.y,r=p.r or 12}end\n"
  +"for _,ball in pairs(w.cast.bolts or{})do if not ball.ended then tail[#tail+1]={x=ball.x,y=ball.y,r=14}end end\n"
  +"if w.cast.beamX then tail[#tail+1]={x=w.cast.beamX,y=440,r=22}\n"
  +"elseif #tail==0 and w.cast.center then tail[#tail+1]={x=w.cast.center,y=430,r=18}end\n"
  +"w.breakTail=#tail>0 and{ticks=12,items=tail}or nil\n"
  +"w.projectiles={};w.breaks=w.breaks+1\n");
 once("if w.hazard and not(c and c.move.kind=='exposure')then\nlocal N=spec.platforms[w.hazard.zone]\n",
  "if w.breakTail then\n"
  +"local q=w.breakTail.ticks/12\n"
  +"for _,item in ipairs(w.breakTail.items)do\nlocal rad=math.max(4,math.floor(item.r*q))\nO(l,item.x-rad,item.y-rad,rad*2,rad*2,R..'55')\nend\n"
  +"end\n"
  +"if w.hazard and not(c and c.move.kind=='exposure')then\nlocal N=spec.platforms[w.hazard.zone]\n");
 return source.slice(0,low)+s+source.slice(high);
}
