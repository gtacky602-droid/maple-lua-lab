import assert from 'node:assert/strict';

// Dvalin WD01/WD02/WD04-WD08 (main #519, 94238a32): draw the exact hit shapes.
// - Dive, bite, giant-orb burst and rain columns fill their hit shape: pale before,
//   teal on exactly the hit ticks; the dive draws the capsule tested on that tick.
// - Wind bolts fill the pixels hit on that tick (final tick included) with an 18 px orb
//   inside that area instead of a 28 px orb above it.
// - The floor crack is a solid strip only on ticks the floor is tested; the cast warning
//   and the re-warning use a translucent colour. The giant orb lands inside its burst.
// Packed names used below: O=rect, E=clamp, ba=orb, R=teal, X=pale, S=purple,
// W,v=mode,profile, l=layer, ab=projectile, aB=hazards, z=dragon.
export function installDvalinHitInk(source){
 const begin='modules["weekly-dvalin"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 for(const added of ['capsuleFill','boltFill','diveX','h.live','lastTick']) assert(!s.includes(added),added);
 for(const known of [
  "local R,X,S,ink='#51ddda','#e3ffff','#c775f1','#223554'\n",
  'local function E(x,a,b)return math.max(a,math.min(b,x))end\n',
  "local function O(f,x,y,w,h,at)f.draws[#f.draws+1]={kind='rect',x=x,y=y,w=w,h=h,color=at}end\n"
 ]) assert.equal(s.split(known).length,2,known);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 // Logic.
 once('p.x,p.y=nx,ny;if t>=D then p.ended=true end\n',
  '-- Keep this tick\'s swept segment for the drawing; the final tick is drawn too.\n'
  +'p.fromX,p.fromY,p.lastTick=p.x,p.y,t\np.x,p.y=nx,ny;if t>=D then p.ended=true end\n');
 once("local h=w.hazard\nif not h or w.cast and w.cast.move.kind=='exposure'then return end\nif h.warning>0 then h.warning=h.warning-1;return end\nif h.remaining<=0 then w.hazard=nil;return end\nh.remaining=h.remaining-1\n",
  "local h=w.hazard\nif not h then return end\n"
  +"-- live: the floor was tested on this tick. The drawing turns solid only then.\n"
  +"h.live=false\n"
  +"if w.cast and w.cast.move.kind=='exposure'then return end\n"
  +"if h.warning>0 then h.warning=h.warning-1;return end\nif h.remaining<=0 then w.hazard=nil;return end\n"
  +"h.remaining=h.remaining-1;h.live=true\n");
 once("local q=(t-72)/30;local x=c.dir<0 and c.right-(c.right-c.left)*q or c.left+(c.right-c.left)*q\nC.hitFieldCapsule(",
  "local q=(t-72)/30;local x=c.dir<0 and c.right-(c.right-c.left)*q or c.left+(c.right-c.left)*q\nc.diveX=x\nC.hitFieldCapsule(");
 // Fill helpers, after the packed rect/text.
 once("local function ah(f,x,y,aS,at,aL)f.draws[#f.draws+1]={kind='text',x=x,y=y,text=aS,color=at,size=aL or 12}end\n",
  "local function ah(f,x,y,aS,at,aL)f.draws[#f.draws+1]={kind='text',x=x,y=y,text=aS,color=at,size=aL or 12}end\n"
  +"local hurt,warn=R..'44',X..'22'\n"
  +"-- Pixels whose centre lies inside the capsule tested by C.hitFieldCapsule\n"
  +"-- (segment left..right at height y). Equal neighbouring rows share a rectangle.\n"
  +"local function capsuleFill(f,left,right,y,radius,color)\n"
  +" local run\n"
  +" for py=math.floor(y-radius),math.ceil(y+radius)-1 do\n"
  +"  local dy=py+.5-y\n"
  +"  local half=radius*radius-dy*dy\n"
  +"  if half>0 then\n"
  +"   half=math.sqrt(half)\n"
  +"   local first,ending=math.floor(left-half-.5)+1,math.ceil(right+half-.5)\n"
  +"   if ending<=first then run=nil\n"
  +"   elseif run and run.first==first and run.ending==ending then run.draw.h=run.draw.h+1\n"
  +"   else\n"
  +"    O(f,first,py,ending-first,1,color)\n"
  +"    run={first=first,ending=ending,draw=f.draws[#f.draws]}\n"
  +"   end\n"
  +"  end\n"
  +" end\n"
  +"end\n"
  +"-- Pixels a wind bolt covers while it moves (x0,y0)-(x1,y1) on one tick. A pixel\n"
  +"-- belongs to the bolt when every 20 x 50 body touching it is hit by the bolt's\n"
  +"-- test, which holds exactly when the four bodies touching it by a corner are hit.\n"
  +"local function boltFill(f,x0,y0,x1,y1,color)\n"
  +" local dx,dy=x1-x0,y1-y0\n"
  +" local length=dx*dx+dy*dy\n"
  +" local function struck(cx,cy)\n"
  +"  local u=length>0 and E(((cx-x0)*dx+(cy-y0)*dy)/length,0,1) or 0\n"
  +"  local px,py=x0+u*dx,y0+u*dy\n"
  +"  return math.abs(px-cx)<20 and py>cy-37 and py<cy+37\n"
  +" end\n"
  +" local function inside(px,py)\n"
  +"  local x,y=px+.5,py+.5\n"
  +"  return struck(x-10,y-25) and struck(x+10,y-25) and struck(x-10,y+25) and struck(x+10,y+25)\n"
  +" end\n"
  +" local first,ending=math.floor(math.min(x0,x1)-10)-1,math.ceil(math.max(x0,x1)+10)+1\n"
  +" local run\n"
  +" for py=math.floor(math.min(y0,y1)-12)-1,math.ceil(math.max(y0,y1)+12)+1 do\n"
  +"  local left,right=first,ending\n"
  +"  while left<=right and not inside(left,py) do left=left+1 end\n"
  +"  while right>=left and not inside(right,py) do right=right-1 end\n"
  +"  if left>right then run=nil\n"
  +"  elseif run and run.left==left and run.right==right then run.draw.h=run.draw.h+1\n"
  +"  else\n"
  +"   O(f,left,py,right-left+1,1,color)\n"
  +"   run={left=left,right=right,draw=f.draws[#f.draws]}\n"
  +"  end\n"
  +" end\n"
  +"end\n");
 // Drawing.
 once("for x=c.left,c.right,18 do O(l,x,474,10,3,t>=72 and R or X)end\n",
  "for x=c.left,c.right,18 do O(l,x,474,10,3,t>=72 and R or X)end\n"
  +"-- Before the pass: the whole swept path. During it: the capsule tested on this tick.\n"
  +"if t>=72 then\nif c.diveX then capsuleFill(l,c.diveX-18,c.diveX+18,450,28,hurt) end\n"
  +"else\nlocal reach=(c.right-c.left)*(102-72-1)/(102-72)\nlocal from=c.dir<0 and c.right-reach or c.left\n"
  +"capsuleFill(l,from-18,from+reach+18,450,28,warn)\nend\n");
 once("for x=c.biteLeft,c.biteRight,16 do O(l,x,473,8,3,t>=90 and R or X)end\n",
  "for x=c.biteLeft,c.biteRight,16 do O(l,x,473,8,3,t>=90 and R or X)end\n"
  +"-- The bite box (half of the perch, 70 px tall) fills on its hit ticks [90,102).\n"
  +"O(l,c.biteLeft,410,c.biteRight-c.biteLeft,70,t>=90 and hurt or warn)\n");
 once("O(l,c.left,475,c.right-c.left,3,R)\nif t>=120 then local q=E((t-120)/60,0,1);ba(l,c.center,210+240*q,96,W,v)end\n",
  "O(l,c.left,475,c.right-c.left,3,R)\n"
  +"-- The burst covers the whole platform up to 90 px; it fills on [180,192).\n"
  +"O(l,c.left,390,c.right-c.left,90,t>=180 and hurt or warn)\n"
  +"-- The orb lands on the floor and stays inside the burst (90 px tall).\n"
  +"if t>=120 then local q=E((t-120)/60,0,1);ba(l,c.center,210+270*q,90,W,v)end\n");
 once("O(l,c.left,474,c.right-c.left,4,S);ah(l,c.center,450,'亀裂・別の足場へ',X)\n",
  "O(l,c.left,474,c.right-c.left,4,S..'66');ah(l,c.center,450,'亀裂・別の足場へ',X)\n");
 once("O(l,x-25,474,50,4,X)\nif t>=D-36 then",
  "O(l,x-25,474,50,4,X)\n"
  +"-- Each drop's column (50 x 90) fills on its 12 hit ticks.\n"
  +"O(l,x-25,390,50,90,t>=D and hurt or warn)\n"
  +"if t>=D-36 then");
 once("for _,aM in pairs(c.bolts)do if not aM.ended then ba(l,aM.x,aM.y,28,W,v)end end\n",
  "for _,aM in pairs(c.bolts)do if aM.lastTick==t then\n"
  +"-- The area hit on this tick, with the orb (18 px, facing its travel) centred inside it.\n"
  +"boltFill(l,aM.fromX,aM.fromY,aM.x,aM.y,hurt)\n"
  +"C.drawDvalinWeeklyArt(l,aM.x,aM.y+9,'orb',18,W,v,aM.x<aM.fromX)\n"
  +"end end\n");
 once("for x=N.x+4,N.x+N.w-8,20 do O(l,x,476,12,4,S)end\nah(l,N.x+N.w/2,464,w.hazard.warning>0 and'亀裂・再予告'or'危険な床',S)\n",
  "-- Solid strip over the whole platform while the floor is tested; dashes while it re-warns.\n"
  +"if w.hazard.live then O(l,N.x,476,N.w,4,S)\n"
  +"else for x=N.x+4,N.x+N.w-8,20 do O(l,x,476,12,4,S..'66')end end\n"
  +"ah(l,N.x+N.w/2,464,w.hazard.live and'危険な床'or'亀裂・再予告',S)\n");
 return source.slice(0,low)+s+source.slice(high);
}
