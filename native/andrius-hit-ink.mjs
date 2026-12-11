import assert from 'node:assert/strict';

// Andrius WA02/WA06/WA08/WA09/WA11 (main #511, 362e6569): draw exactly the hit shapes on
// exactly their hit ticks. Tail sweep box amber on [72,84); interlude runs show the capsule
// tested on that tick and the landing box turns amber on [456,468); each icicle column is
// outlined on [at,at+12); the phantom shows its swept capsule; ice shards and wind blades
// paint the pixels of the tick's swept hit test (final tick included); the cold floor is a
// solid strip over its whole span.
// Packed names used below: l=clamp, X=rect, H=line, j=layer, T=ice, P=wind, M=pale,
// V=area, v=capsule, W=bolt ending tick. The packed phantom never had main's foot strip,
// so the capsule outline is added after the phantom body instead of replacing a strip.
// The packed-only blade chevron keeps its shape; its rows outside the hit use the blade
// pre-warning colour instead of the attack colour.
export function installAndriusHitInk(source){
 const begin='modules["weekly-andrius"]=function()';
 const low=source.indexOf(begin);
 assert(low>=0 && source.indexOf(begin,low+1)<0);
 const next=source.indexOf('modules["',low+begin.length);
 const high=next<0?source.length:next;
 let s=source.slice(low,high);
 for(const added of ['boxInk','sweptInk','runFrom','phantomFrom','lastTick']) assert(!s.includes(added),added);
 for(const known of [
  "local T,P,M,ink='#74ddff','#b9f4d9','#efffff','#233855'\n",
  'local function l(x,a,b)return math.max(a,math.min(b,x))end\n',
  "local function X(f,x,y,w,h,K)f.draws[#f.draws+1]={kind='rect',x=x,y=y,w=w,h=h,color=K}end\n",
  'function O.observe(f,s,w,spec,aA,Y)\n',
  "local j={draws={}};"
 ]) assert.equal(s.split(known).length,2,known);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 // Melee box: add the tail sweep and share the outline as boxInk.
 once(' local function drawMeleeZone(layer,c,floor,camera,paint)\n',' local boxInk\n local function drawMeleeZone(layer,c,floor,camera,paint)\n');
 once("   top,color=leapTop,t<108 and '#93e2f6' or '#ffdcb0'\n  else return end\n  left,right=math.max(0,left)-camera,math.min(960,right)-camera\n",
  "   top,color=leapTop,t<108 and '#93e2f6' or '#ffdcb0'\n"
  +"  elseif kind=='tail' and c.left and t<84 then\n"
  +"   -- The tail sweep box (behind the body) turns amber exactly on its hit ticks [72,84).\n"
  +"   left,right=c.left,c.right\n"
  +"   top,color=420,t<72 and '#a0e9fb' or '#ffdfa1'\n"
  +"  else return end\n"
  +"  boxInk(layer,left,right,top,floor,camera,color,paint)\n"
  +" end\n"
  +" -- Outline of a field area [left,right] x [top,floor]; its interior is the hit rectangle.\n"
  +" function boxInk(layer,left,right,top,floor,camera,color,paint)\n"
  +"  left,right=math.max(0,left)-camera,math.min(960,right)-camera\n");
 // Swept bolt pixels, placed before the charge zone like main.
 once(' local function drawChargeZone(layer,c,camera,paint)\n',
  " -- Pixels whose centre passes bolt()'s test for the segment (x0,y0)-(x1,y1): the\n"
  +" -- closest point of the segment lies within `radius` on both axes. Rows are\n"
  +" -- scanned inward from both ends and equal neighbouring rows share one rectangle.\n"
  +" local function sweptInk(layer,x0,y0,x1,y1,radius,camera,color,paint)\n"
  +"  local dx,dy=x1-x0,y1-y0\n"
  +"  local length=dx*dx+dy*dy\n"
  +"  local function inside(px,py)\n"
  +"   local x,y=px+.5,py+.5\n"
  +"   local u=length>0 and l(((x-x0)*dx+(y-y0)*dy)/length,0,1) or 0\n"
  +"   return math.abs(x0+u*dx-x)<radius and math.abs(y0+u*dy-y)<radius\n"
  +"  end\n"
  +"  local first,ending=math.floor(math.min(x0,x1)-radius)-1,math.ceil(math.max(x0,x1)+radius)+1\n"
  +"  local run\n"
  +"  for py=math.floor(math.min(y0,y1)-radius)-1,math.ceil(math.max(y0,y1)+radius)+1 do\n"
  +"   local left,right=first,ending\n"
  +"   while left<=right and not inside(left,py) do left=left+1 end\n"
  +"   while right>=left and not inside(right,py) do right=right-1 end\n"
  +"   if left>right then run=nil\n"
  +"   elseif run and run.left==left and run.right==right then run.draw.h=run.draw.h+1\n"
  +"   else\n"
  +"    paint(layer,left-camera,py,right-left+1,1,color)\n"
  +"    run={left=left,right=right,draw=layer.draws[#layer.draws]}\n"
  +"   end\n"
  +"  end\n"
  +" end\n"
  +" local function drawChargeZone(layer,c,camera,paint)\n");
 // Logic: keep each bolt's swept segment, the interlude run and the phantom sweep.
 once('p.x,p.y=nx,ny;if t>=W then p.ended=true end\n','p.fromX,p.fromY,p.lastTick=p.x,p.y,t\np.x,p.y=nx,ny;if t>=W then p.ended=true end\n');
 once('if t>=150 and t<174 then v(s,w,c.seen[1],c.lastX1 or c.entry1,e.x,442,38,m.damage);c.lastX1=e.x\nelseif t>=318 and t<342 then v(s,w,c.seen[2],c.lastX2 or c.entry2,e.x,442,38,m.damage);c.lastX2=e.x\n',
  'if t>=150 and t<174 then c.runFrom,c.runTo=c.lastX1 or c.entry1,e.x;v(s,w,c.seen[1],c.runFrom,c.runTo,442,38,m.damage);c.lastX1=e.x\nelseif t>=318 and t<342 then c.runFrom,c.runTo=c.lastX2 or c.entry2,e.x;v(s,w,c.seen[2],c.runFrom,c.runTo,442,38,m.damage);c.lastX2=e.x\n');
 once("v(s,w,c.seen[1],c.lastPhantomX or c.entry,x,446,25,m.damage,'anemo');c.lastPhantomX=x\n",
  "c.phantomFrom=c.lastPhantomX or c.entry\nv(s,w,c.seen[1],c.phantomFrom,x,446,25,m.damage,'anemo');c.lastPhantomX=x\n");
 // Packed-only blade chevron (not in main): its outer rows (|i|>=2) reach 4px past the swept
 // hit shape in the wind attack colour. Keep the shape and paint those rows in the blade path
 // pre-warning colour P..'66' (#b9f4d966, the blades warning line of this module;
 // main weekly-andrius.lua:581 wind..'66').
 once("      X(layer,bolt.x-c.dir*i*i*2-6,bolt.y+i*5,13,5,math.abs(i)<2 and M or P)\n",
  "      X(layer,bolt.x-c.dir*i*i*2-6,bolt.y+i*5,13,5,math.abs(i)<2 and M or P..'66')\n");
 // Drawing.
 once("if t>=342 and t<468 then H(j,spec.center-100,spec.center+100,476,T);B(j,480,390,'着地予告',M)end\n",
  "if t>=342 and t<468 then H(j,spec.center-100,spec.center+100,476,T);B(j,480,390,'着地予告',M)end\n"
  +"-- Each run draws the capsule tested on this tick; the landing box turns amber on [456,468).\n"
  +"if c.runFrom and (t>=150 and t<174 or t>=318 and t<342) then capsuleInk(j,c.runFrom,c.runTo,442,38,s.camera,'#ffe0ad',false,X) end\n"
  +"if t>=342 and t<468 then boxInk(j,spec.center-100,spec.center+100,400,spec.floorY,s.camera,t<456 and '#93e2f6' or '#ffdcb0',X) end\n");
 once('H(j,x-25,x+25,c.floorY-4,T)\nif t>=at-36 then\n',
  'H(j,x-25,x+25,c.floorY-4,T)\n'
  +"-- The icicle's hit column (50 x 110 above the locked floor) is outlined on [at,at+12).\n"
  +"if t>=at then boxInk(j,x-25,x+25,c.floorY-110,c.floorY,s.camera,'#ffdcb0',X) end\n"
  +'if t>=at-36 then\n');
 once("if c.phantomX and t<=120 then C.drawAndriusWeeklyArt(j,c.phantomX,480,'awake-run',100,aA,Y,c.phantomDir>0)end\n",
  "if c.phantomX and t<=120 then\nC.drawAndriusWeeklyArt(j,c.phantomX,480,'awake-run',100,aA,Y,c.phantomDir>0)\n"
  +"-- The capsule swept on this tick (radius 25 at y446).\n"
  +"capsuleInk(j,c.phantomFrom or c.phantomX,c.phantomX,446,25,s.camera,'#ffd2a0',false,X)\nend\n");
 once("for _,p in pairs(c.bolts)do if not p.ended then\nlocal K=m=='blades'and P or T\nX(j,p.x-6,p.y-24,12,48,K);X(j,p.x-11,p.y-10,22,20,M)\nend end\n",
  "for _,p in pairs(c.bolts)do if not p.ended or p.lastTick==t then\n"
  +"-- Paint exactly the pixels this tick's hit test covers, then a pale core.\n"
  +"local r=p.radius\n"
  +"sweptInk(j,p.fromX or p.x,p.fromY or p.y,p.x,p.y,r,s.camera,m=='blades'and P or T,X)\n"
  +"X(j,p.x-3-s.camera,p.y-r+1,6,2*r-2,M)\n"
  +"end end\n");
 once("for _,h in ipairs(w.hazards)do H(j,h.left,h.right,475,T);B(j,(h.left+h.right)/2,460,'冷気',T)end\n",
  "-- Cold floor: a solid strip on the floor over the whole damaging span [left,right].\n"
  +"for _,h in ipairs(w.hazards)do X(j,h.left-s.camera,spec.floorY-3,h.right-h.left,3,T);B(j,(h.left+h.right)/2,460,'冷気',T)end\n");
 return source.slice(0,low)+s+source.slice(high);
}
