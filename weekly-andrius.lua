return function(C)
 local wolf={entranceResistance='風・氷 無効 / 物理 有効'}
 local avoid=C.aiAvoidTarget
 local ice,wind,pale,ink='#74ddff','#b9f4d9','#efffff','#233855'
 local roarPulses,roarHeight={108,138,168},390
 local phantomRadius=25
 local function clamp(x,a,b)return math.max(a,math.min(b,x))end
 local function roarBounds(x)return clamp(x-240,40,920),clamp(x+240,40,920)end
 local function actorKey(s,a) return s.actorOwners and a or a.id end
 local function lerp(a,b,q)return a+(b-a)*q end
 local function active(s)
  local w,spec=C.currentWeeklyBoss(s)
  return w and spec.controller=='andrius' and w or nil,spec
 end
 local function target(s)
  local a=s.actors[s.active];if a.hp>0 then return a end
  for _,other in ipairs(s.actors)do if other.hp>0 then return other end end
 end
 local function remove(s,w)
  for i=#s.enemies,1,-1 do if s.enemies[i]==w.primary then table.remove(s.enemies,i)end end
 end
 local function body(w,x,y)
  local e=w.primary;e.x,e.y=x,y;e.hitTop=y-130;e.hitBottom=y
 end
 function wolf.spawn(s,w,spec)
  w.stage,w.pose,w.index,w.notice='P1','ready',1,spec.noticeTicks
  w.transitioned,w.transitionPending,w.transitions=false,false,0
  w.awakened=false
  w.hazards,w.falls={},0
  local e=w.primary;e.dir=-1;e.resist=spec.resist;e.underground=false
  body(w,spec.center,spec.floorY)
 end
 function wolf.attach(s,w,spec)
  remove(s,w);s.enemies[#s.enemies+1]=w.primary
  s.grappleNodes={};s.selectedGrapple=1
  for _,a in ipairs(s.actors)do a.grapple=nil end
 end
 function wolf.cleanup(s,w,spec)
  remove(s,w);w.cast=nil;w.hazards={};w.primary.underground=true
  w.stage=w.primary.hp<=0 and 'finished' or 'P1'
 end
 function wolf.share(w,actors)
  if w.cast then
   local c=w.cast
   C.shareFieldHits(c.seen,actors)
   C.shareFieldHits({c.counts},actors)
   for _,bolt in pairs(c.bolts) do C.shareFieldHits({bolt.seen},actors) end
  end
  for _,h in ipairs(w.hazards) do C.shareFieldHits({h.hits},actors) end
 end
 -- Spin warning and contact share the facing fixed at the beginning of the cast.
 local function spinBounds(c)
  return c.origin-(c.dir>0 and 114.4 or 176),c.origin+(c.dir>0 and 176 or 114.4)
 end
 local function swipeBounds(c)
  local near,far=c.origin+c.dir*20,c.origin+c.dir*176
  return math.min(near,far),math.max(near,far)
 end
 local swipeTop=410
 -- Landing warning and contact share the footprint fixed when the leap locks.
 local leapTop=400
 local boxInk
 local function drawMeleeZone(layer,c,floor,camera,paint)
  local kind,t=c.move.kind,c.tick
  local left,right,top,color
  if kind=='spin' and t>=1 and t<108 then
   left,right=spinBounds(c)
   top,color=floor-120,t<84 and '#85e5ff' or '#ffe5bf'
  elseif kind=='swipe' and t>=1 and t<72 then
   left,right=swipeBounds(c)
   top,color=swipeTop,t<60 and '#a0e9fb' or '#ffdfa1'
  elseif kind=='leap' and c.left and t<120 then
   left,right=c.left,c.right
   top,color=leapTop,t<108 and '#93e2f6' or '#ffdcb0'
  elseif kind=='tail' and c.left and t<84 then
   -- The tail sweep box (behind the body) turns amber exactly on its hit ticks [72,84).
   left,right=c.left,c.right
   top,color=420,t<72 and '#a0e9fb' or '#ffdfa1'
  else return end
  boxInk(layer,left,right,top,floor,camera,color,paint)
 end
 -- Outline of a field area [left,right] x [top,floor]; its interior is the hit rectangle.
 function boxInk(layer,left,right,top,floor,camera,color,paint)
  left,right=math.max(0,left)-camera,math.min(960,right)-camera
  paint(layer,left,top,right-left,2,color)
  paint(layer,left,floor-2,right-left,2,color)
  paint(layer,left,top,2,floor-top,color)
  paint(layer,right-2,top,2,floor-top,color)
  -- A dashed floor marker remains readable behind foreground bodies.
  for x=left+4,right-4,16 do
   paint(layer,x,floor-6,math.min(6,right-x),3,color)
  end
 end
 -- Charge path shared by the moving body, its warning and the contact overlay.
 local function chargeX(c,t)
  return c.origin+(c.finish-c.origin)*math.max(0,math.min(23,t-84))/24
 end
 local function capsuleInk(layer,from,to,centerY,radius,camera,color,solid,paint)
  local lo,hi=math.min(from,to),math.max(from,to)
  -- Trace the two-pixel shell of the horizontal swept capsule at pixel centers.
  local function span(radius,dy)
   local width=math.sqrt(radius*radius-dy*dy)
   return math.max(0,math.floor(lo-width-.5)+1),math.min(960,math.ceil(hi+width-.5))
  end
  local last={}
  for y=centerY-radius,centerY+radius-1 do
   local dy=y+.5-centerY
   local left,right=span(radius,dy)
   local a,b=right,right
   if not solid and math.abs(dy)<radius-2 then a,b=span(radius-2,dy) end
   local shade=color
   if solid then
    if dy < -radius*.35 then shade='#dbfaff' elseif dy>radius*.45 then shade='#70c9e5' end
   end
   local nextRow={}
   local function edge(x,ending)
    if ending<=x then return end
    local id=x..':'..ending..shade
    local r=last[id]
    if r then r.h=r.h+1
    else
     paint(layer,x-camera,y,ending-x,1,shade)
     r=layer.draws[#layer.draws]
    end
    nextRow[id]=r
   end
   edge(left,a)
   edge(b,right)
   last=nextRow
  end
 end
 -- Pixels whose centre passes bolt()'s test for the segment (x0,y0)-(x1,y1): the
 -- closest point of the segment lies within `radius` on both axes. Rows are
 -- scanned inward from both ends and equal neighbouring rows share one rectangle.
 local function sweptInk(layer,x0,y0,x1,y1,radius,camera,color,paint)
  local dx,dy=x1-x0,y1-y0
  local length=dx*dx+dy*dy
  local function inside(px,py)
   local x,y=px+.5,py+.5
   local u=length>0 and clamp(((x-x0)*dx+(y-y0)*dy)/length,0,1) or 0
   return math.abs(x0+u*dx-x)<radius and math.abs(y0+u*dy-y)<radius
  end
  local first,ending=math.floor(math.min(x0,x1)-radius)-1,math.ceil(math.max(x0,x1)+radius)+1
  local run
  for py=math.floor(math.min(y0,y1)-radius)-1,math.ceil(math.max(y0,y1)+radius)+1 do
   local left,right=first,ending
   while left<=right and not inside(left,py) do left=left+1 end
   while right>=left and not inside(right,py) do right=right-1 end
   if left>right then run=nil
   elseif run and run.left==left and run.right==right then run.draw.h=run.draw.h+1
   else
    paint(layer,left-camera,py,right-left+1,1,color)
    run={left=left,right=right,draw=layer.draws[#layer.draws]}
   end
  end
 end
 local function drawChargeZone(layer,c,camera,paint)
  if c.move.kind~='dash' or not c.finish or c.tick>=108 then return end
  local active=c.tick>=84
  local from=active and c.dashFrom or c.origin
  local to=active and c.dashTo or chargeX(c,107)
  if not from or not to then return end
  capsuleInk(layer,from,to,442,38,camera,active and '#ffe0ad' or '#aff2ff',false,paint)
 end
 local function wavePath(c)
  local start=c.origin+c.dir*70
  return start,start+c.dir*650
 end
 local function drawWaveZone(layer,c,floor,camera,paint)
  if c.tick<1 or c.tick>168 then return end
  if c.tick<90 then
   local from,to=wavePath(c)
   capsuleInk(layer,from,to,floor-14,18,camera,'#83d7ef',false,paint)
  elseif c.waveFrom and c.waveX then
   capsuleInk(layer,c.waveFrom,c.waveX,floor-14,18,camera,'#b6ecff',true,paint)
  end
 end
 local function start(s,w,spec,id)
  if not id then
   local order=w.stage=='P2' and spec.rotation or spec.opening
   id=order[w.index];w.index=w.index%#order+1
  end
  local m=spec.moves[id];local e=w.primary;local a=target(s)
  if m.kind~='tail' then e.dir=(a and a.x or e.x-1)>=e.x and 1 or -1 end
  local c={move=m,tick=0,dir=e.dir,origin=e.x,originY=e.y,seen={{},{},{}},counts={},bolts={}}
  c.variant=m.kind=='tail' and a and math.abs(a.x-e.x)>220 and 'ranged' or 'melee'
  c.total=c.variant=='ranged' and m.rangedTotal or m.total
  if id=='WA06' then
   w.stage='INTERLUDE';w.transitioned=true;w.transitionPending=false;w.transitions=w.transitions+1
   c.entry1,c.end1,c.entry2,c.end2=160,800,800,160
  end
  w.cast=c
 end
 local function lock(s,w,spec,c)
  local e=w.primary;local a=target(s);local x=a and a.x or spec.center
  local m=c.move.kind
  c.center=c.origin
  if m=='swipe' then c.left,c.right=swipeBounds(c)
  elseif m=='tail' then
   c.left,c.right=math.min(c.origin-c.dir*20,c.origin-c.dir*145),math.max(c.origin-c.dir*20,c.origin-c.dir*145)
   c.targets={clamp(x-35,40,920),clamp(x,40,920),clamp(x+35,40,920)}
  elseif m=='leap' then
   c.center=clamp(x,210,750);c.left,c.right=c.center-88,c.center+88
  elseif m=='dash' then
   c.finish=clamp(x,210,750)
   if math.abs(c.finish-c.origin)<100 then c.finish=clamp(c.origin+c.dir*220,210,750)end
   c.dir=c.finish>=c.origin and 1 or -1;e.dir=c.dir
   c.left,c.right=math.min(c.origin,c.finish)-45,math.max(c.origin,c.finish)+45
  elseif m=='spin' then
   c.left,c.right=spinBounds(c)
  elseif m=='wave' or m=='blades' then
   c.startX,c.finishX=wavePath(c)
  elseif m=='rain' then
   c.points={};c.floorY=spec.floorY
   local left,right=90,870
   for _,p in ipairs(spec.platforms)do
    if p.y<480 and a and a.ground and math.abs(a.y-p.y)<3 and a.x>=p.x and a.x<=p.x+p.w then
     c.floorY=p.y;left,right=p.x+26,p.x+p.w-26
    end
   end
   for i,offset in ipairs({-120,0,120})do c.points[i]=clamp(x+offset,left,right)end
  elseif m=='roar' then c.left,c.right=roarBounds(c.origin)
  elseif m=='phantom' then
   c.entry=x<480 and 800 or 160;c.finish=c.entry==800 and 160 or 800
   c.left,c.right=math.min(c.entry,c.finish)-phantomRadius,math.max(c.entry,c.finish)+phantomRadius
   c.phantomDir=c.finish>c.entry and 1 or -1
  end
 end
 local function transitionPosition(w,c,spec)
  local t=c.tick
  local x,y=spec.center,spec.floorY
  if t>=150 and t<174 then x=lerp(c.entry1,c.end1,(t-150)/24);w.primary.dir=1
  elseif t>=318 and t<342 then x=lerp(c.entry2,c.end2,(t-318)/24);w.primary.dir=-1
  elseif t>=420 and t<456 then
   local q=(t-420)/36;x=lerp(c.entry2,spec.center,q);y=spec.floorY-158.4*4*q*(1-q);w.primary.dir=-1;w.pose='leap'
  elseif t>=456 then x=spec.center;w.pose=t>=504 and 'ready' or 'land'
  else x=spec.center+280*math.sin(t/35);y=320;w.primary.dir=math.cos(t/35)>=0 and 1 or -1 end
  body(w,x,y)
  w.primary.underground=t<504
  if t>=468 then w.awakened=true end
 end
 function wolf.prepare(s,w,spec,_,dt)
  if w.phase=='available' then w.phase='notice' end
  if w.phase=='notice' then w.notice=w.notice-1;if w.notice<=0 then w.phase='combat' end;return end
  if not w.transitioned and w.primary.hp<=w.primary.maxhp*.5 then w.transitionPending=true end
  if not w.cast then start(s,w,spec,w.transitionPending and 'WA06' or nil)end
  local c=w.cast;c.tick=c.tick+1;local m,t=c.move,c.tick
  if t==m.lock and m.kind~='interlude' then lock(s,w,spec,c)end
  w.pose=({swipe='swipe',tail='tail',leap='leap',dash='run',spin='tail',interlude='run',wave='rise',blades='rise',rain='ready',roar='howl',phantom='howl'})[m.kind]
  if m.kind=='leap' then
   if t<72 then w.pose='land' end
   if t>=72 and t<108 then local q=(t-72)/36;body(w,lerp(c.origin,c.center,q),spec.floorY-158.4*4*q*(1-q))
   elseif t>=108 then body(w,c.center,spec.floorY);w.pose='land' end
  elseif m.kind=='dash' then
   if t<84 then w.pose='land' end
   if t>=84 and t<108 then body(w,chargeX(c,t),spec.floorY)
   elseif t>=108 then body(w,c.finish,spec.floorY);w.pose='land' end
  elseif m.kind=='interlude' then transitionPosition(w,c,spec)
  end
 end
 local function area(s,w,seen,left,right,top,damage,bottom,element)
  C.hitFieldArea(s,{id=w.primary.id,owner=w.primary,damageSkill=w.cast.move.id,y=bottom or 480,damageElement=element or 'cryo'},seen,left,right,top,damage,bottom)
 end
 local function capsule(s,w,seen,oldx,newx,y,radius,damage,element)
  C.hitFieldCapsule(s,{id=w.primary.id,owner=w.primary,damageSkill=w.cast.move.id,damageElement=element or 'cryo'},seen,oldx,newx,y,radius,damage)
 end
 local function bolt(s,w,c,index,spawn,ending,y,damage,element,targets)
  local t=c.tick
  if t<spawn or t>ending then return end
  local p=c.bolts[index]
  if p and p.ended then return end
  if not p then
   local x=c.startX or c.origin-c.dir*80
   p={x=x,y=y,start=x,seen={},radius=element=='anemo' and 16 or 10};c.bolts[index]=p
  end
  local q=clamp((t-spawn+1)/(ending-spawn),0,1)
  local nx=lerp(p.start,targets and targets[index] or c.finishX,q)
  local ny=targets and lerp(400,y,q) or y
  -- Fixed swept projectile path; cap is shared across all blades/pieces of this cast.
  local dx,dy=nx-p.x,ny-p.y;local length=dx*dx+dy*dy
  for _,a in ipairs(s.actors)do
   local key=actorKey(s,a)
   if a.hp>0 and not p.seen[key] and (c.counts[key] or 0)<2 then
    local u=length>0 and clamp(((a.x-p.x)*dx+(a.y-25-p.y)*dy)/length,0,1) or 0
    local x,cy=p.x+u*dx,p.y+u*dy
    if math.abs(x-a.x)<p.radius+10 and cy+p.radius>a.y-50 and cy-p.radius<a.y then
     p.seen[key]=true
     local before=a.hp
     C.damageActor(s.actorOwners and s.actorOwners[a] or s,a,damage,{id=w.primary.id,x=x,y=cy+30,damageElement=element},true,true,c.move.id)
     if a.hp<before then c.counts[key]=(c.counts[key] or 0)+1 end
    end
   end
  end
  -- Keep this tick's swept segment for the drawing; the final tick is drawn too.
  p.fromX,p.fromY,p.lastTick=p.x,p.y,t
  p.x,p.y=nx,ny;if t>=ending then p.ended=true end
 end
 local function hazard(s,w,spec)
  for i=#w.hazards,1,-1 do
   local h=w.hazards[i]
   if h.remaining<=0 then table.remove(w.hazards,i)
   else
    for _,a in ipairs(s.actors)do
     local key=actorKey(s,a)
     if a.hp>0 and a.ground and math.abs(a.y-spec.floorY)<3 and a.x>=h.left and a.x<=h.right
      and s.t+1e-8>=(h.hits[key] or 0) then
      h.hits[key]=s.t+1;C.damageActor(s.actorOwners and s.actorOwners[a] or s,a,spec.floorDamage,{id=w.primary.id,damageElement='cryo'},false,true,h.sourceSkill)
     end
    end
    h.remaining=h.remaining-1
   end
  end
 end
 function wolf.finish(s,w,spec)
  if w.phase~='combat' or not w.cast then return end
  local c=w.cast;local m,t=c.move,c.tick;local e=w.primary
  if not w.transitioned and e.hp<=e.maxhp*.5 then w.transitionPending=true end
  if m.kind=='swipe' and t>=60 and t<72 then area(s,w,c.seen[1],c.left,c.right,swipeTop,m.damage)
  elseif m.kind=='tail' then
   if t>=72 and t<84 then
    local before={};for i,a in ipairs(s.actors)do before[i]=a.hp end
    area(s,w,c.seen[1],c.left,c.right,420,m.damage)
    for i,a in ipairs(s.actors) do
     if a.hp<before[i] then local key=actorKey(s,a);c.counts[key]=(c.counts[key] or 0)+1 end
    end
   end
   if c.variant=='ranged' then for i=1,3 do bolt(s,w,c,i,90,144,420+(i-1)*24,m.rangedDamage,'cryo',c.targets)end end
  elseif m.kind=='leap' and t>=108 and t<120 then area(s,w,c.seen[1],c.left,c.right,leapTop,m.damage)
  elseif m.kind=='dash' and t>=84 and t<108 then
   c.dashFrom,c.dashTo=c.lastX or c.origin,e.x
   capsule(s,w,c.seen[1],c.dashFrom,c.dashTo,442,38,m.damage);c.lastX=e.x
  elseif m.kind=='spin' and t>=84 and t<108 then area(s,w,c.seen[1],c.left,c.right,360,m.damage)
  elseif m.kind=='interlude' then
   if t>=150 and t<174 then c.runFrom,c.runTo=c.lastX1 or c.entry1,e.x;capsule(s,w,c.seen[1],c.runFrom,c.runTo,442,38,m.damage);c.lastX1=e.x
   elseif t>=318 and t<342 then c.runFrom,c.runTo=c.lastX2 or c.entry2,e.x;capsule(s,w,c.seen[2],c.runFrom,c.runTo,442,38,m.damage);c.lastX2=e.x
   elseif t>=456 and t<468 then area(s,w,c.seen[3],spec.center-100,spec.center+100,400,m.landingDamage)end
  elseif m.kind=='wave' then
   if t>=90 and t<=168 and not c.waveEnded then
    local x=lerp(c.startX,c.finishX,clamp((t-90+1)/78,0,1));c.waveX=x
    c.waveFrom=c.lastWaveX or c.startX
    capsule(s,w,c.seen[1],c.waveFrom,x,spec.floorY-14,18,m.damage)
    c.lastWaveX=x;if t==168 then c.waveEnded=true end
   end
  elseif m.kind=='blades' then
   for i,spawn in ipairs({96,186,276})do bolt(s,w,c,i,spawn,spawn+60,i==2 and 355 or 452,m.damage,'anemo')end
  elseif m.kind=='rain' then
   if t==132 then
    w.hazards={{left=40,right=92.8,sourceSkill=m.id,remaining=360,hits={}},{left=867.2,right=920,sourceSkill=m.id,remaining=360,hits={}}}
   end
   for i,at in ipairs({132,168,204})do if t>=at and t<at+12 then
    area(s,w,c.seen[i],c.points[i]-25,c.points[i]+25,c.floorY-110,m.damage,c.floorY)
   end end
  elseif m.kind=='roar' then
   for i,at in ipairs(roarPulses)do if t>=at and t<at+12 then area(s,w,c.seen[i],c.left,c.right,roarHeight,m.damage,nil,'anemo')end end
  elseif m.kind=='phantom' and t>=72 and t<=120 then
   local x=lerp(c.entry,c.finish,clamp((t-72+1)/48,0,1));c.phantomX=x
   c.phantomFrom=c.lastPhantomX or c.entry
   capsule(s,w,c.seen[1],c.phantomFrom,x,446,phantomRadius,m.damage,'anemo');c.lastPhantomX=x
  end
  hazard(s,w,spec)
  if t>=c.total then
   if m.kind=='interlude' then w.stage='P2';w.awakened=true;w.index=1;e.underground=false end
   w.cast=nil;w.pose='ready';body(w,e.x,spec.floorY)
  end
 end
 function wolf.afterStep(s,w,spec)
  for _,a in ipairs(s.actors)do if a.hp>0 and a.y>560 then
   a.x=clamp(a.x,60,900);a.y=spec.floorY;a.vy=0;a.ground=true;w.falls=w.falls+1
   if not w.waitUntil then C.damageActor(s,a,spec.fallDamage,{id=w.primary.id,damageElement='cryo'},false,true,'fall')end
  end end
 end
 local function upper(s,a,spec)
  local dest=a.x<480 and spec.platforms[2] or spec.platforms[3]
  local x=clamp(a.x,dest.x+24,dest.x+dest.w-24)
  if a.ground and a.y>dest.y+3 and math.abs(a.x-x)<110 then a.buffer=.1 end
  return x
 end
 local function recovery(c)
  local starts={swipe=84,tail=c.variant=='ranged' and 144 or 96,leap=138,dash=120,spin=120,
   interlude=504,wave=168,blades=342,rain=240,roar=180,phantom=120}
  return c.tick>=starts[c.move.kind]
 end
 local function escape(s,w,a,spec,left,right)
  local choices={}
  for _,x in ipairs({left-35,right+35})do
   if x>=20 and x<=940 and (#w.hazards==0 or x>=110 and x<=850)then choices[#choices+1]=x end
  end
  if #choices==0 then return upper(s,a,spec)end
  table.sort(choices,function(x,y)return math.abs(x-a.x)<math.abs(y-a.x)end)
  return choices[1]
 end
 function C.aiAvoidTarget(s,a)
  local w,spec=active(s)
  if not w or w.waitUntil then return avoid and avoid(s,a)end
  local c=w.cast;if not c then return avoid and avoid(s,a)end
  local m,t=c.move.kind,c.tick
  if recovery(c) then return avoid and avoid(s,a)end
  if m=='interlude' and t<504 then
   local p=a.x<480 and spec.platforms[2] or spec.platforms[3]
   local x=p.x+p.w/2
   if a.ground and a.y>p.y+3 and math.abs(a.x-x)<110 then a.buffer=.1 end
   return x
  end
  local left,right=c.left,c.right
  if m=='roar' then left,right=roarBounds(c.origin)end
  if (m=='dash' or m=='roar') and left and a.x>left-24 and a.x<right+24 then
   if a.y<=spec.platforms[2].y+3 then return nil end
   return escape(s,w,a,spec,left,right)
  elseif (m=='swipe' or m=='tail' or m=='spin' or m=='leap') and c.left and a.x>c.left-24 and a.x<c.right+24 then
   return escape(s,w,a,spec,c.left,c.right)
  elseif m=='wave' and t>=78 and t<170 and a.ground and a.y==480 then a.buffer=.1
  elseif m=='blades' and c.startX then
   for _,p in pairs(c.bolts)do if not p.ended and p.y>420 and math.abs(p.x-a.x)<120 and a.ground then a.buffer=.1 end end
  elseif m=='rain' and c.points then
   for _,x in ipairs(c.points)do if math.abs(a.x-x)<60 then return clamp(a.x+(a.x<480 and 100 or -100),100,860)end end
  elseif m=='phantom' and t>=60 and t<122 and a.ground then a.buffer=.1 end
  for _,h in ipairs(w.hazards)do if a.x>=h.left-12 and a.x<=h.right+12 then return a.x<480 and h.right+50 or h.left-50 end end
  return avoid and avoid(s,a)
 end
 local function rect(f,x,y,w,h,color)f.draws[#f.draws+1]={kind='rect',x=x,y=y,w=w,h=h,color=color}end
 local function text(f,x,y,t,color,size)f.draws[#f.draws+1]={kind='text',x=x,y=y,text=t,color=color,size=size or 12}end
 local function line(f,left,right,y,color,clip)
  for x=left,right,16 do
   local width=clip and math.min(9,right-x) or 9
   if width>0 then rect(f,x,y,width,3,color) end
  end
 end
 local ease=C.stygianEase
 local function wolfPose(c)
  if not c then return end
  local t,kind=c.tick,c.move.kind
  if kind=='roar' then
   -- Lift the muzzle before the howl. Each damaging pulse pushes the mane back.
   local inhale=ease((t-52)/34)*(1-ease((t-169)/23))
   local pulse=0
   for _,at in ipairs(roarPulses) do
    pulse=math.max(pulse,ease((t-at+5)/5)*(1-ease((t-at)/14)))
   end
   if inhale+pulse==0 then return end
   return function(u,v)
    local above=1-v
    local head=1-ease((u-.14)/.43)
    local mane=1-ease(math.abs(u-.40)/.26)
    return (8*inhale*head+14*pulse*mane)*above,
     -(14*inhale*head+11*pulse*mane)*above
   end
  end
  if kind=='swipe' then
   local age=t-60
   local wind=ease((age+48)/27)*(1-ease((age+19)/18))
   local strike=ease((age+13)/16)*(1-ease((age-3)/19))
   local follow=ease((age-1)/13)*(1-ease((age-14)/18))
   if wind+strike+follow==0 then return end
   return function(u,v)
    local raised=math.min(1,(1-v)*2)
    local paw=(1-ease((u-.13)/.48))*raised
    local tail=ease((u-.57)/.34)*raised
    return (18*wind-30*strike)*paw-12*follow*tail,(16*wind+12*strike)*paw-10*follow*tail
   end
  end
  local land=kind=='leap' and 108 or kind=='interlude' and 456
  if not land then return end
  local age=t-land
  local crouch=kind=='leap' and ease((t-41)/24)*(1-ease((t-64)/18)) or 0
  local brace=ease((age+10)/16)*(1-ease((age-6)/30))
  local rise=ease((age-18)/17)*(1-ease((age-35)/25))
  if crouch+brace+rise==0 then return end
  return function(u,v)
   local above=1-v
   local chest=(1-ease((u-.22)/.56))*above
   return (u-.52)*(29*brace+12*crouch)*above,(28*crouch+44*brace-19*rise)*chest+12*brace*above
  end
 end
 -- Sheet 11 floor marks begin
 local floorMarks={
  {
   {'0000000000000000000000000000000000','0000000000000000000000000000000000','0000001000210000000000001222100000','0000120122100000011000000011222000','0002221220000000022000000002222200','0002222210000001233210000002222200','0000122221000000122100000122121000','0000000122210000022000012210000000','0000000000000000011000000000000000','0000000000000000000000000000000000'},
   {'0000000000000000000000000000000000000000000000000000000000','0000000000000000000000000000000000011111000000000000000000','0000000000000000112221000000000000000122222100000000000000','0000000000000012222100000000000000000001222222000110000000','0000000120001222220000000000000000000000022222200012100000','0000002210012222200000000000010000000000002210000002220000','0000122200122222100000000000120000000000001210000012222000','0000222220220022100000000000221000000000002200000022222100','0001222222200012210000000012222210000000011000001222222100','0000222222200000111000000122212210000000000000022221222000','0000122222210000000000000000221000000000000001221102210000','0000001222222100000000000000120000000000000111110121000000','0000000000112221000000000000020000000000122221101100000000','0000000000000000000000000000010000000122211100000000000000','0000000000000000000000000000000000000000000000000000000000','0000000000000000000000000000000000000000000000000000000000'},
   {'00000000000000000000000000000000000000000000000000000000000000000000000000000000000000','00000000000000000000000000000000000000000000000000000000000000000000000000000000000000','00000000000000000000000000001111122221100000000122222222222211000000000000000000000000','00000000000000000000000112222222222210000000000000001112222222221100000000000000000000','00000000000010000000122222222222210000000000000000000000012222222221000001000000000000','00000000001210000012222222222210000000000000000000000000000012222222220001210000000000','00000000122100001222222222222000000000000000000000000000000000122222222000122000000000','00000002221000122222222222210000000000000011000000000000000110012111222000022200000000','00000022220002222222110122200000000000000022000000000011222222222220001100022221000000','00001222200122222220000222100000000000000022000000000000001122222220000000122222000000','00002222200222222100000222100000000000000122100000000000000001222220000000222222100000','00022222202222220000000022100000000000011222221100000000000000122210000002222222100000','00022222222222200000000001210000000001222200222200000000000000022100000022222222100000','00022222222222000000000000000000000000001221210000000000000000000000000222222222001100','00012222222222000000000000000000000000000122200000000000000000000000012222222222012000','00002221222222000000000000000000000000000022100000000000000010000001222222222221221000','00000121022222100000100000000000000000000012000000000000000022100012222222212222210000','00000001101222210000121000000000000000000012000000000000000022200122222221022222100000','00000000000122221100022100000000000000000001000000000000001222222222220100122221000000','00000000000001122222112222100000000000000000000000000000112222222222100001222000000000','00000000000000001122222222221000000000000000000000000012222222222210000022100000000000','00000000000000000000001112222221100000000000000000112222222222110000000100000000000000','00000000000000000000000000000000000000000000000011211111111000000000000000000000000000','00000000000000000000000000000000000000000000000000000000000000000000000000000000000000'},
  },
  {
   {'0000000000000000000000000000000000','0000001000000000000000000001000000','0000132001233200010002332001320000','0003330233310000030000013331133200','0033332331000000231000000233233310','0023333330000003333300000133333300','0001333333100000232000002333332000','0000002333332100030002333332000000','0000000000011100030011100000000000','0000000000000000000000000000000000'},
   {'0000000000000000000000000000000000000000000000000000000000','0000000000000000001122200000000000133322110000000000000000','0000000000000002333331000000000000001333333210001000000000','0000000032000333333100000000000000000013333333001330000000','0000002320013333320000000000100000000000233233300033200000','0000133300233333100000000000300000000000033332000013331000','0002333102333332000000000000320000000000023310000023333200','0023333103322331000000000002330000000000033300000233333300','0033333323102332000000000233233321000000132000002333333300','0033333333000333000000002333233310000000200000133333233200','0013333333200023200000000002330000000000000013332102332000','0000333333321000110000000000320000000000001333220023320000','0000002333332222000000000000310000000000233333313332000000','0000000001223333333210000000200000001233333320121000000000','0000000000000001122232200000000000012221100000000000000000','0000000000000000000000000000000000000000000000000000000000'},
   {'00000000000000000000000000000000000000000000000000000000000000000000000000000000000000','00000000000000000000000000000000111000000000000011122222111000000000000000000000000000','00000000000000000000000112333333333332000001233333333333333333210000000000000000000000','00000000000100000001233333333333321000000000001112233333333333333220000010000000000000','00000000023100000133333333333320000000000000000000000001333333333333200003200000000000','00000002331000023333333333332000000000000000000000000000001333333333330001331000000000','00000133310002333333322333310000000000000120000000000000000003333333332000333200000000','00002333100133333333212333100000000000000230000000001233333333333200133000233320000000','00023333001333333331003332000000000000000331000000001111233333333310002000233332000000','00233331023332333310003331000000000000000333000000000000000133333330000001333333021000','01333331233333323200001332000000000000013333320000000000000002333320000013333333103000','02333333333333233200000133100000000023333213333310000000000000333200000233333333002300','03333333333332333300000001210000000002233323331000000000000002320000003333333333003300','02333333333333333320000000000000000000002333100000000000000001000000233333333332023300','00333233333333333332000123333200000000000333000000000000000000000003333333333331333100','00133313333333333333323333333332000000000332000000000000000132000233333333333333332000','00001330233332222233333333310000000000000231000000000000000333123333333332033333320000','00000011013333332233333333300000000000000130000000000000003333333333323210233332000000','00000000000133333332333333331000000000000020000000000000233333333333220002333200000000','00000000000000123333333333333321000000000000000000000133333333333321000133310000000000','00000000000000000000011123333333332000000000000001233333333333320000013321000000000000','00000000000000000000000000000111111000000000000233333332221100000000000000000000000000','00000000000000000000000000000000000000000000000000000000000000000000000000000000000000'},
  },
  {
   {'0000000000000000000000000000000000','0000001211000000000000000000000000','0000122100000000000000000221000000','0001220000000000000000000013210000','0012210000000000220000000001221000','0002221000000002222000000012221000','0000122210000000220000001222210000','0000000000000000110000122110000000','0000000000000000000000000000000000','0000000000000000000000000000000000'},
   {'0000000000000000000000000000000000000000000000000000000000','0000000000000000001122000000000000000121100000000000000000','0000000000000001222210000000000000000002222200000000000000','0000000011000122221000000000000000000000222220000210000000','0000001220002222210000000000000000000000221000000022100000','0000122200022222100000000000110000000000000000000012220000','0001222100122122100000000000220000000000000000000022222000','0002222100110002100000000012222100000000000000000222222000','0001222100000000000000000012222100000000000000012222220000','0000222210000000000000000000220000000000000000221102100000','0000001221000000000000000000120000000000000012222000000000','0000000001000000000000000000010000000000012222110000000000','0000000000000000000000000000000000000000111100000000000000','0000000000000000000000000000000000000000000000000000000000'},
   {'00000000000000000000000000000000000000000000000000000000000000000000000000000000000000','00000000000000000000000000000000000000000000000000000000000000000000000000000000000000','00000000000000000000000001122222210000000000000000000112222222100000000000000000000000','00000000000000000000012222222210000000000000000000000000012222222210000000000000000000','00000000000000000002222222221000000000000000000000000000000022222222200000000000000000','00000000001210000123222222100000000000000000000000000000000001222222222100012100000000','00000000122100001200002220000000000000000000000000000000000000012222222300001221000000','00000001221000000000012210000000000000000000000000000000000000001220122320000222100000','00000022210000000000002200000000000000000000100000000000000011222222000120000022220000','00001222200000000000001200000000000000000001200000000000001222222222000000000012222100','00002222200000000000000010001220000000000002210000000000000000012222100000000002222200','00022222100000000000000000122200000000000122222100000000000000000022100000000002222210','00022222100000000000000002222200000000001222022200000000000000000002000000000012222210','00012222200000000000000000011221000000000012220000000000000000000000000000000022222200','00002222210000000000000000000000000000000001210000000000000000000000000000000222222100','00000122221000000000000000000000000000000000200000000000000000000000000000012222210000','00000000122100000001000000000000000000000000100000000000000000000000000001222221000000','00000000001220000002200000000000000000000000000000000000000000000000000022222100000000','00000000000000000001221100000000000000000000000000000000000000122000012221100000000000','00000000000000000000022221100000000000000000000000000000000022211000000000000000000000','00000000000000000000001222222110000000000000000000000000001221000000000000000000000000','00000000000000000000000001222222210000000000000000000000000000000000000000000000000000','00000000000000000000000000000000000000000000000000000000000000000000000000000000000000','00000000000000000000000000000000000000000000000000000000000000000000000000000000000000'},
  },
 }
 local floorInk={
  {'#73b1d0','#66c4ed','#429ed9'},
  {'#acfcff','#55d7ff','#248ee4'},
  {'#7db9d0','#78cbe5','#5ab6d9'},
 }
 local function drawRoarMarks(layer,c,t,floor,put)
  local wave=t<128 and 1 or t<158 and 2 or 3
  local age=t-(78+wave*30)
  if age < -24 or age>=22 then return end
  local phase=age<0 and 1 or age<12 and 2 or 3
  local rows=floorMarks[phase][wave]
  local step=3
  local left=c.origin-#rows[1]*step/2
  local top=floor-5-#rows*step
  for iy,row in ipairs(rows) do
   local ix=1
   while ix<=#row do
    local ink=row:sub(ix,ix)
    local last=ix+1
    while last<=#row and row:sub(last,last)==ink do last=last+1 end
    if ink~='0' then put(layer,left+(ix-1)*step,top+(iy-1)*step,(last-ix)*step,step,floorInk[phase][tonumber(ink)]) end
    ix=last
   end
  end
 end
 -- Sheet 11 floor marks end
 function wolf.observe(f,s,w,spec,mode,profile)
  local c=w.cast;local e=w.primary;local b=f.weeklyBoss
  b.stage=w.stage;b.awakened=not not w.awakened;b.transitions=w.transitions;b.transitionPending=w.transitionPending
  b.x,b.y,b.dir,b.falls=e.x,e.y,e.dir,w.falls
  b.move=c and c.move.id;b.tick=c and c.tick;b.variant=c and c.variant
  b.recovery=c and recovery(c) or false
  b.label=w.waitUntil and '試練終了・再挑戦待ち' or c and c.move.title or '王狼の試練'
  b.resistance=wolf.entranceResistance
  if c then
   b.attack={left=c.left,right=c.right,center=c.center,origin=c.origin,finish=c.finish,dir=c.dir,
    startX=c.startX,finishX=c.finishX,points=c.points,floorY=c.floorY,entry=c.entry}
   b.bolts={};for _,p in pairs(c.bolts)do if not p.ended then b.bolts[#b.bolts+1]={x=p.x,y=p.y}end end
   if c.phantomX then b.phantom={x=c.phantomX,dir=c.phantomDir}end
  end
  b.hazards={};for _,h in ipairs(w.hazards)do b.hazards[#b.hazards+1]={left=h.left,right=h.right,remaining=h.remaining}end
  if e.hp<=0 then return end
  local layer={draws={},rectIndex=f.rectIndex,rectBatches=f.rectBatches}
  local pose=c and recovery(c) and 'ready' or w.pose or 'ready';local variant=w.awakened and 'awake' or 'normal'
  if variant=='normal' and (pose=='rise' or pose=='howl')then pose='ready' end
  local height=spec.artHeight
  if c and c.move.kind=='interlude' and e.y==320 then height=110 end
  C.drawAndriusWeeklyArt(layer,e.x-s.camera,e.y,variant..'-'..pose,height,mode,profile,e.dir>0,nil,wolfPose(c))
  if c then
   local m,t=c.move.kind,c.tick
   drawChargeZone(layer,c,s.camera,rect)
   drawMeleeZone(layer,c,spec.floorY,s.camera,rect)
   local tellEnd=({tail=84})[m]
   if c.left and tellEnd and t<tellEnd then
    line(layer,c.left,c.right,476,ice)
   end
   if m=='roar' then drawRoarMarks(layer,c,t,spec.floorY,rect) end
   if m=='roar' and t<180 then
    local left,right=roarBounds(c.origin)
    local pulse
    for i,at in ipairs(roarPulses) do if t>=at and t<at+12 then pulse=i;break end end
    local edge=pulse and '#ffd2a0' or wind
    line(layer,left,right,roarHeight,edge,true)
    line(layer,left,right,spec.floorY-4,edge,true)
    rect(layer,left,roarHeight,3,spec.floorY-roarHeight,edge)
    rect(layer,right-3,roarHeight,3,spec.floorY-roarHeight,edge)
    text(layer,c.origin,220,pulse and ('北風の咆哮 '..pulse..'/3') or '咆哮の範囲',pale,15)
    for _,p in ipairs(spec.platforms)do if p.y<roarHeight then
     line(layer,p.x,p.x+p.w,p.y-3,wind)
     text(layer,p.x+p.w/2,p.y-15,'上段は安全',wind)
    end
    end
   end
   if recovery(c) then text(layer,e.x,e.y-200,'反撃の好機',wind)end
   if m=='tail' and c.variant=='ranged' then text(layer,e.x,300,'尾＋氷片3本',ice)end
   if m=='rain' and t>=71 and t<132 then
    for _,dx in ipairs({-14,0,14}) do
     rect(layer,c.origin+dx-4,250,9,7,ice)
     rect(layer,c.origin+dx-1,257,3,6,ice)
    end
   end
   if m=='wave' then
    drawWaveZone(layer,c,spec.floorY,s.camera,rect)
   elseif m=='blades' and c.startX then
    text(layer,e.x,270,'低 → 高 → 低（1.5秒間隔）',wind)
    for i,spawn in ipairs({96,186,276})do
     local dy=i==2 and 246 or 258
     rect(layer,e.x-18+i*12,dy,7,7,t<spawn and wind or pale)
     if t<spawn then
      local y=i==2 and 355 or 452;line(layer,math.min(c.startX,c.finishX),math.max(c.startX,c.finishX),y,wind..'66')
     end
    end
   elseif m=='dash' and t>=108 and t<138 then
    local q=1-(t-108)/30
    for dx=-48,48,24 do rect(layer,e.x+dx-8,472,16,4,ice..string.format('%02x',math.floor(170*q))) end
   elseif m=='interlude' then
    if t>=60 and t<174 then line(layer,120,840,476,ice);text(layer,72,420,'→',pale,35)end
    if t>=228 and t<342 then line(layer,120,840,476,ice);text(layer,888,420,'←',pale,35)end
    if t>=342 and t<468 then line(layer,spec.center-100,spec.center+100,476,ice);text(layer,480,390,'着地予告',pale)end
    -- Each run draws the capsule tested on this tick; the landing box turns amber on [456,468).
    if c.runFrom and (t>=150 and t<174 or t>=318 and t<342) then capsuleInk(layer,c.runFrom,c.runTo,442,38,s.camera,'#ffe0ad',false,rect) end
    if t>=342 and t<468 then boxInk(layer,spec.center-100,spec.center+100,400,spec.floorY,s.camera,t<456 and '#93e2f6' or '#ffdcb0',rect) end
    if t>=504 then text(layer,e.x,280,'反撃の好機',wind)end
   elseif m=='rain' and c.points then
    if t<132 then
     line(layer,40,92.8,476,'#6599c0');line(layer,867.2,920,476,'#6599c0')
     text(layer,67,460,'冷気床の予兆',ice);text(layer,893,460,'冷気床の予兆',ice)
    end
    for i,x in ipairs(c.points)do
     local at=96+i*36
     if t<at+12 then
      line(layer,x-25,x+25,c.floorY-4,ice)
      -- The icicle's hit column (50 x 110 above the locked floor) is outlined on [at,at+12).
      if t>=at then boxInk(layer,x-25,x+25,c.floorY-110,c.floorY,s.camera,'#ffdcb0',rect) end
      if t>=at-36 then
       local y=lerp(190,c.floorY-15,clamp((t-at+36)/36,0,1));rect(layer,x-8,y-30,16,30,pale);rect(layer,x-3,y-42,6,12,ice)
      end
     end
    end
   elseif m=='phantom' and c.entry then
    if t<=120 then
     line(layer,c.left,c.right,476,wind)
     text(layer,c.entry,420,c.phantomDir>0 and '→' or '←',pale,28)
     if c.phantomX then
      C.drawAndriusWeeklyArt(layer,c.phantomX,480,'awake-run',100,mode,profile,c.phantomDir>0,.6)
      -- The capsule swept on this tick (radius 25 at y446), not a foot strip below it.
      capsuleInk(layer,c.phantomFrom or c.phantomX,c.phantomX,446,phantomRadius,s.camera,'#ffd2a0',false,rect)
     end
    end
   end
   for _,p in pairs(c.bolts)do if not p.ended or p.lastTick==t then
    -- Paint exactly the pixels this tick's hit test covers, then a pale core.
    local r=p.radius
    sweptInk(layer,p.fromX or p.x,p.fromY or p.y,p.x,p.y,r,s.camera,m=='blades' and wind or ice,rect)
    rect(layer,p.x-3-s.camera,p.y-r+1,6,2*r-2,pale)
   end end
  end
  -- Cold floor: a solid strip on the floor over the whole damaging span [left,right].
  for _,h in ipairs(w.hazards)do rect(layer,h.left-s.camera,spec.floorY-3,h.right-h.left,3,ice);text(layer,(h.left+h.right)/2,460,'冷気',ice)end
  local draws={};local prefix=#(f.storyPortals or {})*4
  for i=1,prefix do draws[#draws+1]=f.draws[i]end
  for _,d in ipairs(layer.draws)do draws[#draws+1]=d end
  for i=prefix+1,#f.draws do draws[#draws+1]=f.draws[i]end
  f.draws=draws
  text(f,480,72,w.stage=='INTERLUDE' and '疾走試練 / 入口と着地点を見る' or w.stage=='P2' and '北風形態' or '氷牙形態',pale,13)
  text(f,480,91,b.resistance,ice,11)
 end
 return wolf
end
