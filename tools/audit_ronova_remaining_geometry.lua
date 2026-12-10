-- Host-only adapter for Ronova's RN02/RN03/RN06/RN09/RN12. Production modules
-- receive a private context; the hit geometry is captured from the real collision
-- calls (stygian geometry bodyContact/eachContact and the verdict -> A.down call),
-- before actor footprint, invulnerability and once-per-owner filtering.
return function(C,loadModule)
 local function noop() end
 local frame={hit={},damage={},warning={},events={}}
 local function up(fn,key)
  for i=1,200 do
   local k,v=debug.getupvalue(fn,i)
   if k==key then return v,i end
   if not k then break end
  end
  error('Missing runtime upvalue '..key)
 end
 local ctx=setmetatable({drawFieldDisplayArt=noop,drawBossPose=noop,drawBracedBoss=noop,
  combatEvent=function(s) s.events[#s.events+1]={} end,
  damageActor=function(_,a,amount,_,_,_,skill)
   frame.events[#frame.events+1]='damageActor:'..tostring(skill)..':'..amount
   return 0
  end},{__index=C})
 local G=loadModule('stygian-geometry')
 local inside=up(G.bodyContact,'includes')
 local RG=setmetatable({},{__index=G})
 RG.bodyContact=function(g)
  -- Exact solid pixel rows of the submitted shape (pixel centres through the
  -- production inclusion test). Actor padding is not added to the hazard.
  for y=math.floor(g.top),math.ceil(g.bottom)-1 do
   local start
   for x=math.floor(g.left),math.ceil(g.right) do
    if inside(g,x+.5,y+.5) then start=start or x
    elseif start then frame.hit[#frame.hit+1]={start,y,x-start,1};start=nil end
   end
  end
  return false
 end
 RG.boltContact=function(x,y,nx,ny,r)
  for py=math.floor(math.min(y,ny)-r),math.ceil(math.max(y,ny)+r)-1 do
   local left
   for px=math.floor(math.min(x,nx)-r),math.ceil(math.max(x,nx)+r) do
    if G.distance2(px+.5,py+.5,x,y,nx,ny)<=r*r then left=left or px
    elseif left then frame.hit[#frame.hit+1]={left,py,px-left,1};left=nil end
   end
  end
  return false
 end
 local floorY
 local function scanX(test)
  -- Position-only predicates: evaluate the real predicate for an active actor
  -- at every world column, on the floor and 150 px up. They must agree.
  local x0
  for x=0,960 do
   local yes=false
   if x<960 then
    yes=test(x+.5,floorY)
    assert(test(x+.5,floorY-150)==yes,'height-dependent predicate')
   end
   if yes then x0=x0 or x
   elseif x0 then frame.hit[#frame.hit+1]={x0,0,x-x0,floorY};x0=nil end
  end
 end
 RG.eachContact=function(s,r,seen,collides,hit)
  if r.cast.key~='RN12' then return G.eachContact(s,r,seen,collides,hit) end
  local a=s.actors[s.active]
  scanX(function(x,y) return collides({x=x,y=y,hp=100,id=a.id},a.id,s) end)
  -- The real call over the real actors, damage suppressed by the host.
  return G.eachContact(s,r,seen,collides,function(party,actor,key)
   frame.events[#frame.events+1]='contact:'..actor.id
  end)
 end
 local probing=false
 local A={log=noop}
 function A.down(s,r,a,kind)
  if probing then probing='hit';return false end
  frame.events[#frame.events+1]='down:'..kind..':'..a.id
  return true
 end
 function A.lose(s,r,n,c,dodgable)
  local amount=math.min(r.life,n)
  r.life=r.life-amount
  frame.events[#frame.events+1]='lifeLoss:'..amount..(dodgable and ':dodgable' or ':split')
  return amount
 end
 function A.gain(s,r,n)
  r.life=math.min(r.spec.life.max,r.life+n)
  frame.events[#frame.events+1]='lifeGain:'..n
 end
 local R=loadModule('stygian-ronova-moves')(ctx,RG,A)
 local rv=loadModule('stygian-ronova-view')(ctx,RG,R)
 local battleCues=up(rv,'battleCues')
 local objectives=up(rv,'objectives')
 local painter=up(rv,'painter')
 local verdict,slot=up(R.tick,'verdict')
 debug.setupvalue(R.tick,slot,function(s,r,c,p)
  if not p.waived and not p.verdict then
   local a=s.actors[s.active]
   scanX(function(x,y)
    local saved,final=p.verdict,p.finalVerdict
    s.actors[s.active]={x=x,y=y,hp=100,id=a.id}
    probing=true
    verdict(s,r,c,p)
    local hit=probing=='hit'
    probing=false
    s.actors[s.active]=a
    p.verdict,p.finalVerdict=saved,final
    return hit
   end)
  end
  return verdict(s,r,c,p)
 end)
 local ink,crimson,pink='#432036','#d44862','#ff91a8'
 local function classify(d,c,floor)
  -- Attack colours a player reads as "this hurts now".
  for _,g in ipairs(c.waveFrame or {}) do
   if d.x==g.left and math.abs(d.w-(g.right-g.left))<1e-6 and
      (d.y==g.top and (d.color==ink or d.color==pink) or d.y==g.bottom-4 and d.color==crimson) then
    return 'damage'
   end
  end
  if d.color==pink and d.x==0 and d.w==960 then return 'damage' end
  if c.key=='RN02' and d.y==floor-9 and d.h==4 and d.color==crimson then return 'warning' end
  -- RN06 pre-verdict floor rail (same painter as RN08's verdict rail).
  if c.key=='RN06' and d.y==floor-4 and d.h==4 and d.color==crimson and d.opacity==.90 then return 'warning' end
 end
 return function(spec,key,branch,dir)
  floorY=spec.arena.floor
  local a={hp=100,id=1,x=dir==-1 and 272 or 688,y=floorY,ground=true}
  local s={t=0,active=1,camera=0,actors={a,{hp=100,id=2,x=dir==-1 and 228 or 732,y=floorY}},events={}}
  local b={x=dir==-1 and 686 or 274,y=floorY,id=2,dir=dir,hp=100,maxhp=100}
  local run={boss=b,spec=spec,rules={damageScale=1},generation=0,protected=0,serial=0,
   life=spec.life.max,echoes={},age=0,status='fighting',stage=1}
  s.endgameRun=run
  local card=key
  if key=='RN09' and branch~='' then card=branch:match('^after(RN%d%d)') end
  if branch:match('p3') then run.stage=3 elseif branch:match('p4') then run.stage=4 end
  if branch=='life1' then run.life=1 end
  if branch=='protected' then run.protected=1 end
  if branch=='wall' then
   -- The wave reaches the arena wall (and is removed) before its 96-tick life ends.
   a.x=dir==-1 and spec.arena.left+30 or spec.arena.right-30
   b.x=a.x-dir*220
  end
  local c=R.begin(s,run,card)
  run.cast=c
  if branch=='waived' then R.waive(s,c) end
  local first=0
  if key=='RN09' and branch~='' then first=c.recover end
  local current=-1
  local function stepTo(t)
   assert(t==current+1,'ticks must advance by one')
   current=t
   frame={hit={},damage={},warning={},events={}}
   c.t=t;run.age=t;s.t=t/60
   if t>0 and t<=c.stop then
    local p=R.progress(s,c)
    -- Player inputs for the branch: walk onto the next objective instantly.
    if (branch=='collected' or branch=='exempt') and not p.done then
     for _,item in ipairs(p.shadows) do
      if not item.taken then a.x,a.y=item.x,item.sole;break end
     end
    elseif branch:match('arrived') and t>=90 and not p.arrived then
     local point=spec.arena.road[p.passed+1]
     a.x,a.y=point[1],point[2]
    end
    R.tick(s,run,c)
   end
   if t<c.stop then
    local dst={draws={}}
    local paint=painter(dst,s.camera)
    local rect=function(...)
     local n=#dst.draws
     paint(...)
     for i=n+1,#dst.draws do
      local d=dst.draws[i]
      local role=classify(d,c,floorY)
      if role then frame[role][#frame[role]+1]={d.x+s.camera,d.y,d.w,d.h} end
     end
    end
    local v={}
    battleCues(rect,run,c,v)
    objectives(rect,s,run,c,R.progress(s,c),v)
   end
  end
  local last=c.stop
  return function(t)
   if t==first and current<first-1 then
    for i=0,first-1 do stepTo(i) end
   end
   stepTo(t)
   local events={}
   for i,e in ipairs(frame.events) do events[i]=e end
   return t,frame.hit,frame.damage,frame.warning,events,c.stop,c.recover
  end,first,last
 end
end
