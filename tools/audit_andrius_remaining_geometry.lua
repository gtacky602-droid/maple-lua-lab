-- Host-only adapter for WA02, WA06, WA08, WA09 and WA11 (weekly Andrius).
-- The production controller runs unchanged. Damage is suppressed; hit geometry
-- is taken from the real calls (hitFieldArea / hitFieldCapsule), from the swept
-- segment of each ice/wind bolt evaluated this tick, and from the cold-floor
-- hazards evaluated this tick. Drawings come from wolf.observe().
return function(C, loadModule)
 local function noop() end
 local frame,current
 local ctx=setmetatable({drawAndriusWeeklyArt=noop,damageActor=noop,
  combatEvent=function(s) s.events[#s.events+1]={} end},{__index=C})
 local function span(out,left,py,px)
  out[#out+1]={left,py,px-left,1}
 end
 -- Same predicate as C.hitFieldCapsule with the actor's 20x50 box removed.
 local function capsuleRows(out,x0,x1,y,r)
  local lo,hi=math.min(x0,x1),math.max(x0,x1)
  for py=math.floor(y-r),math.ceil(y+r)-1 do
   local dy=py+.5-y
   local left
   for px=math.floor(lo-r)-1,math.ceil(hi+r)+1 do
    local cx=px+.5
    local dx=math.max(0,lo-cx,cx-hi)
    if dx*dx+dy*dy<r*r then left=left or px
    elseif left then span(out,left,py,px);left=nil end
   end
  end
 end
 -- weekly-andrius bolt(): closest point of the tick's segment to the actor,
 -- then |dx|<r+10 and |dy|<r+25. With the actor box removed: |Q-P|inf<r.
 local function boltRows(out,x0,y0,x1,y1,r)
  local dx,dy=x1-x0,y1-y0
  local length=dx*dx+dy*dy
  for py=math.floor(math.min(y0,y1)-r)-1,math.ceil(math.max(y0,y1)+r)+1 do
   local left
   for px=math.floor(math.min(x0,x1)-r)-1,math.ceil(math.max(x0,x1)+r)+1 do
    local x,y=px+.5,py+.5
    local u=length>0 and math.max(0,math.min(1,((x-x0)*dx+(y-y0)*dy)/length)) or 0
    local qx,qy=x0+u*dx,y0+u*dy
    if math.abs(qx-x)<r and math.abs(qy-y)<r then left=left or px
    elseif left then span(out,left,py,px);left=nil end
   end
  end
 end
 ctx.hitFieldArea=function(_,source,_,l,r,top,_,bottom)
  if source.damageSkill==current then frame.hit[#frame.hit+1]={l,top,r-l,(bottom or source.y)-top} end
 end
 ctx.hitFieldCapsule=function(_,source,_,x0,x1,y,radius)
  if source.damageSkill==current then capsuleRows(frame.hit,x0,x1,y,radius) end
 end
 local wolf=loadModule('weekly-andrius')(ctx)
 local ice,wind,pale='#74ddff','#b9f4d9','#efffff'
 -- Attack colours read as "this hurts now". Outlines are filled row by row
 -- (each frame has at most one outlined attack shape of these colours).
 local OUTLINE={['#ffdfa1']=true,['#ffdcb0']=true,['#ffe0ad']=true,['#ffd2a0']=true}
 local BOLT={[ice]=true,[wind]=true}
 local WARN={['#a0e9fb']=true,['#93e2f6']=true,['#aff2ff']=true,['#b9f4d966']=true,['#6599c0']=true}
 local function pixels(d)
  local l,r=math.max(0,math.ceil(d.x-.5)),math.min(960,math.ceil(d.x+d.w-.5))
  local t,b=math.max(0,math.ceil(d.y-.5)),math.min(540,math.ceil(d.y+d.h-.5))
  return l,r,t,b
 end
 local function start(spec,key,dir)
  local move,branch=key:match('^(WA%d%d)%-?(.*)$')
  current=move
  local m=spec.moves[move]
  local b={x=dir==-1 and 686 or 274,y=480,id=2,dir=dir,hp=100,maxhp=100,resist={}}
  local a={hp=100,maxhp=100,id=1,x=dir==-1 and 272 or 688,y=480,ground=true}
  local s={t=0,active=1,camera=0,actors={a},events={},enemies={b}}
  local p2=move~='WA02' and move~='WA06' or branch:find('p2')~=nil
  local w={primary=b,phase='combat',index=1,stage=p2 and 'P2' or 'P1',awakened=p2,
   transitioned=move~='WA06',transitionPending=false,transitions=move~='WA06' and 1 or 0,
   hazards={},falls=0,pose='ready'}
  -- Choose exactly this card through the production selector; WA10 follows
  -- only to keep the cold floor of WA09 ticking until it expires.
  spec.rotation={move,'WA10'};spec.opening={move,'WA10'}
  if move=='WA02' and not branch:find('ranged') then a.x=b.x+dir*120 end
  if move=='WA06' then b.hp=50 end
  if move=='WA09' and branch=='wall' then a.x=dir==-1 and 40 or 920 end
  if move=='WA09' and branch=='platform' then
   local p=spec.platforms[dir==-1 and 2 or 3]
   a.x,a.y=p.x+p.w/2,p.y
  end
  local total=m.total
  if move=='WA02' and branch:find('ranged') then total=m.rangedTotal end
  local last=move=='WA09' and math.max(total,132+360) or total
  local created=setmetatable({},{__mode='k'})
  local hooked=setmetatable({},{__mode='k'})
  return function(t)
   s.t=t/60
   frame={hit={},damage={},warning={}}
   wolf.prepare(s,w,spec,nil,1/60)
   local c=w.cast
   assert(c, 'no cast')
   local inMove=c.move.id==move
   if inMove and t~=c.tick then error('tick drift '..t..' '..c.tick) end
   if not hooked[c.bolts] then
    hooked[c.bolts]=true
    setmetatable(c.bolts,{__newindex=function(tbl,k,v) rawset(tbl,k,v);created[v]={x=v.x,y=v.y} end})
   end
   local before={}
   for _,p in pairs(c.bolts) do before[p]={x=p.x,y=p.y,ended=p.ended} end
   wolf.finish(s,w,spec)
   if inMove then
    for _,p in pairs(c.bolts) do
     local from=before[p] or created[p]
     if from and not from.ended then boltRows(frame.hit,from.x,from.y,p.x,p.y,p.radius) end
    end
   end
   -- hazard(): every entry left in the list after finish() was evaluated now.
   for _,h in ipairs(w.hazards) do
    if h.sourceSkill==move then frame.hit[#frame.hit+1]={h.left,spec.floorY-3,h.right-h.left,3} end
   end
   local f={draws={},weeklyBoss={}}
   wolf.observe(f,s,w,spec,'rect','standard')
   local rows={}
   for _,d in ipairs(f.draws) do
    if d.kind=='rect' then
     if d.color==ice and d.y==spec.floorY-3 and d.h==3 and d.w>9 then
      -- persistent cold floor strip (drawn for every live hazard)
      frame.damage[#frame.damage+1]={d.x+s.camera,d.y,d.w,d.h}
     elseif inMove and OUTLINE[d.color] then
      local l,r,top,bottom=pixels(d)
      for y=top,bottom-1 do
       if l<r then
        local row=rows[y]
        if row then row[1]=math.min(row[1],l);row[2]=math.max(row[2],r)
        else rows[y]={l,r} end
       end
      end
     elseif inMove and (move=='WA02' or move=='WA08') and BOLT[d.color] and d.w>=10 then
      -- bolt bodies (rows of the swept shape); dashes are 9 wide, pips 7, the pale core 6
      frame.damage[#frame.damage+1]={d.x+s.camera,d.y,d.w,d.h}
     elseif inMove and (WARN[d.color] or (d.color==ice or d.color==wind) and d.h==3 and d.w<=9) then
      -- warning outlines, and the dashed floor lines of the runs, icicles and phantom
      frame.warning[#frame.warning+1]={d.x+s.camera,d.y,d.w,d.h}
     end
    end
   end
   for y,row in pairs(rows) do frame.damage[#frame.damage+1]={row[1],y,row[2]-row[1],1} end
   return t,frame.hit,frame.damage,frame.warning
  end,1,last
 end
 return start
end
