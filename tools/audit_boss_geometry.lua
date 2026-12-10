-- Host-only probes. Production modules receive a private context. Only the body art,
-- damage application and bookkeeping are suppressed. Capture the submitted hazard
-- geometry before actor footprint, invulnerability and once-per-swing filtering.
return function(C, loadModule, packed)
 local function noop() end
 local ctx=setmetatable({drawAndriusWeeklyArt=noop,drawBracedBoss=noop,drawSocketArt=noop,
  drawFieldDisplayArt=noop, combatEvent=function(s) s.events[#s.events+1]={} end},{__index=C})
 local function up(fn,key)
  for i=1,100 do
   local k,v=debug.getupvalue(fn,i)
   if k==key then return v end
   if not k then break end
  end
  error('Missing runtime upvalue '..key)
 end
 local G=loadModule('stygian-geometry')
 local inside=up(G.bodyContact,packed and 'k' or 'includes')
 local masks={}
 local function solidRows(g)
  local key=table.concat({g.kind,g.left,g.right,g.top,g.bottom,g.x,g.y,g.direction,
   g.unit,g.u0,g.u1,g.v0,g.v1,g.radius or 0,g.a0 or 0,g.a1 or 0,g.height or 0},':')
  if not masks[key] then
   local spans={}
   for y=math.floor(g.top),math.ceil(g.bottom)-1 do
    local start
    for x=math.floor(g.left),math.ceil(g.right) do
     if inside(g,x+.5,y+.5) then start=start or x
     elseif start then spans[#spans+1]={start,y,x-start,1};start=nil end
    end
   end
   masks[key]=spans
  end
  return masks[key]
 end
 local frame
 local bodyContact=G.bodyContact
 G.bodyContact=function(g,actor)
  if frame.observing then return bodyContact(g,actor) end
  for _,span in ipairs(solidRows(g)) do frame.hit[#frame.hit+1]=span end
  return false
 end
 -- boltContact sweeps this disk along the segment; actor padding is excluded.
 G.boltContact=function(x,y,nx,ny,r)
  for py=math.floor(math.min(y,ny)-r),math.ceil(math.max(y,ny)+r)-1 do
   local left
   for px=math.floor(math.min(x,nx)-r),math.ceil(math.max(x,nx)+r) do
    if G.distance2(px+.5,py+.5,x,y,nx,ny)<=r*r then left=left or px
    elseif left then frame.hit[#frame.hit+1]={left,py,px-left,1};left=nil end
   end
  end
  return false
 end
 local M=loadModule('stygian-capitano-moves')(ctx,G)
 local draw=M.drawShape
 M.drawShape=function(rect,g,color,active,lock)
  local out=active and frame.damage or frame.warning
  draw(function(...)
   local n=#frame.output.draws
   rect(...)
   if #frame.output.draws>n then
    local d=frame.output.draws[n+1]
    out[#out+1]={d.x+frame.camera,d.y,d.w,d.h}
   end
  end,g,color,active,lock)
 end
 local captain=loadModule('stygian-capitano')(ctx,M)
 local wolf=loadModule('weekly-andrius')(ctx)
 ctx.drawDvalinWeeklyArt,ctx.drawBossPose=noop,noop
 local dragon=loadModule('weekly-dvalin')(ctx)
 local RG=setmetatable({},{__index=G})
 local contact=G.eachContact
 RG.eachContact=function(s,r,seen,collides,hit)
  if r.cast.key~='RN07' then return contact(s,r,seen,collides,hit) end
  -- RN07 uses the actor's X only. Evaluate its actual predicate along the
  -- full navigable width instead of substituting the independently drawn curtains.
  local x0
  for x=0,960 do
   local yes=x<960 and collides({x=x+.5,y=480,hp=100},1,s)
   if yes then x0=x0 or x
   elseif x0 then frame.hit[#frame.hit+1]={x0,0,x-x0,r.spec.arena.floor};x0=nil end
  end
 end
 RG.drawShape=function(rect,g,col,active,locked)
  frame.receiving=active and frame.damage or frame.warning
  G.drawShape(rect,g,col,active,locked)
  frame.receiving=nil
 end
 local R=loadModule('stygian-ronova-moves')(ctx,RG,{log=noop})
 local rv=loadModule('stygian-ronova-view')(ctx,RG,R)
 local battleCues=up(rv,packed and 'H' or 'battleCues')
 local painter=up(rv,packed and 'J' or 'painter')
 ctx.hitFieldArea=function(_,source,_,l,r,top,_,bottom)
  frame.hit[#frame.hit+1]={l,top,r-l,(bottom or source.y)-top}
 end
 local function start(spec,key,dir)
  local a={hp=100,id=1,x=dir==-1 and 272 or 688,y=480,ground=true}
  local s={t=0,active=1,camera=0,actors={a},events={}}
  local b={x=dir==-1 and 686 or 274,y=480,id=2,dir=dir,hp=100,maxhp=100}
  if key:sub(1,2)=='WS' then
   return loadModule('tools/audit_signora_shapes')(ctx,loadModule,up,s,a,b,spec,key,dir)
  end
  if key:sub(1,2)=='FK' then
   local fg=setmetatable({},{__index=G})
   local fm=loadModule('stygian-farka-moves')(ctx,fg)
   local fv=loadModule('stygian-farka-view')(ctx,fg,fm)
   local fd=loadModule('stygian-farka')(ctx,fg,fm,fv)
   local cueDraw,paint=up(fv,'cues'),up(fv,'painter')
   -- This controller keeps the preview outline and adds a coloured inner flash
   -- on active ticks. Use the role of the actual cue submitted to drawShape.
   local actualCues=fm.cues
   fm.cues=function(r,c)
    local result=actualCues(r,c)
    for _,z in ipairs(result) do frame.roles[z.area]=z.active and 'damage' or 'warning' end
    return result
   end
   fg.drawShape=function(rect,g,...)
    frame.receiving=assert(frame.roles[g])
    G.drawShape(rect,g,...)
    frame.receiving=nil
   end
   local run={boss=b,age=0,stage=1,phaseAt=0,clock=0,status='fighting',solo={},
    index=1,serial=0,remainder=0,rules={damageScale=1},spec=spec,nextChain='A'}
   local move,variant=key:match('^(FK%d%d)%-?(%u?)$')
   if variant~='' then run.nextChain=variant end
   up(up(fd.finish,'tick'),'start')(s,run,move)
   return function(t)
    s.t=t/60
    frame={hit={},damage={},warning={},roles={}}
    if t>0 then fd.finish(s,run,spec,1/60) end
    if run.cast then
     frame.observing=true
     local dst={draws={}}
     local output=paint(dst,s.camera)
     cueDraw(function(...)
      local n=#dst.draws
      output(...)
      if #dst.draws==n then return end
      local d=dst.draws[n+1]
      local role=frame.receiving
      -- The active inset is immediately followed by its bottom highlight.
      -- Keep the rotated blade strokes too, independently of the capsule.
      if not role then
       if frame.expectBottom and d.color=='#fff7df' and d.opacity==.94 then role='damage' end
       frame.expectBottom=d.opacity==.31 and d.translucentFill
       if frame.expectBottom or d.opacity==.95 and d.rotation then role='damage' end
      end
      if role then
       frame[role][#frame[role]+1]={d.x+s.camera,d.y,d.w,d.h,d.rotation}
      end
     end,run,run.cast.child,{})
     frame.observing=false
    end
    return t,frame.hit,frame.damage,frame.warning
   end,0,run.cast.card.total_ticks
  end
  if key:sub(1,2)=='XB' then
   local XG=setmetatable({},{__index=G})
   XG.drawShape=function(rect,g,color,active,lock)
    local out=active and frame.damage or frame.warning
    G.drawShape(function(...)
     local n=#frame.output.draws
     rect(...)
     if #frame.output.draws>n then
      local d=frame.output.draws[n+1]
      out[#out+1]={d.x+s.camera,d.y,d.w,d.h}
     end
    end,g,color,active,lock)
   end
   local xm=loadModule('stygian-xbalanque-moves')(ctx,XG)
   local xd=loadModule('stygian-xbalanque')(ctx,XG,xm)
   local run={boss=b,age=0,stage=1,clock=0,phase='ready',status='fighting',solo={},
    ordinary=0,serial=0,remainder=0,rules={attackScale=1},spec=spec}
   local move,variant=key:match('^(XB%d%d)%-?(%u?)$')
   if variant=='' then variant=nil end
   local initiate=up(up(up(xd.finish,packed and 'aP' or 'tick'),packed and 'W' or 'nextMove'),packed and 'ac' or 'start')
   initiate(s,run,spec,move,variant)
   local total=run.cast.total
   return function(t)
    s.t=t/60;run.age=t
    frame={hit={},damage={},warning={},output={draws={},endgameRun={}}}
    if t>0 then xd.finish(s,run,spec,1/60) end
    frame.observing=true
    xd.observe(frame.output,s,run,spec,'rect','standard')
    frame.observing=false
    -- Only the two opaque body colours define the projectile. The detached tail
    -- is a direction/motion cue, and the white highlight sits within the body.
    for _,d in ipairs(frame.output.draws) do
     if d.kind=='rect' and ((d.color==xm.ash and d.opacity==.9) or
        (d.color==xm.fire and d.opacity==.93)) then
      frame.damage[#frame.damage+1]={d.x+s.camera,d.y,d.w,d.h}
     end
    end
    return t,frame.hit,frame.damage,frame.warning
   end,0,total
  end
  if key:sub(1,2)=='RN' then
   local run={boss=b,spec=spec,rules={damageScale=1},generation=0,protected=0,serial=0}
   s.endgameRun=run
   local c=R.begin(s,run,key)
   run.cast=c
   return function(t)
    frame={hit={},damage={},warning={}}
    c.t=t
    if t>0 then R.tick(s,run,c) end
    local dst={draws={}}
    local paint=painter(dst,s.camera)
    battleCues(function(...)
     local n=#dst.draws
     paint(...)
     if frame.receiving and #dst.draws>n then
      local d=dst.draws[n+1]
      frame.receiving[#frame.receiving+1]={d.x+s.camera,d.y,d.w,d.h}
     end
    end,run,c,{})
    return t,frame.hit,frame.damage,frame.warning
   end,0,c.stop,c.data.lock_ticks[1]
  end
  if key:sub(1,2)=='WH' then
   return loadModule('tools/audit_heretic_geometry')(ctx,loadModule,up,s,b,spec,key,packed)
  end
  local cardId=key:match('^(LW%d%d)') or key
  local m=spec.moves[cardId]
  if key:sub(1,2)=='WM' then
   local mfx=loadModule('weekly-false-moon-attacks')(ctx)
   local moon=loadModule('weekly-false-moon')(ctx,mfx)
   local actualCover=mfx.coverAt
   mfx.coverAt=function(spec,actor)
    if not frame.observing and key=='WM08' then
     for i in ipairs(spec.cover.pointsU) do
      local ward=mfx.ward(spec,i)
      local mid=(ward.lo+ward.hi)/2
      local probe={hp=1,x=mid,y=ward.y}
      local l,r,t,b
      for x=0,959 do
       probe.x=x+.5
       if actualCover(spec,probe)==i then l=l or x;r=x+1 end
      end
      probe.x=mid
      for y=0,539 do
       probe.y=y+.5
       if actualCover(spec,probe)==i then t=t or y;b=y+1 end
      end
      if l and t then frame.hit[#frame.hit+1]={l,t,r-l,b-t,'safe'} end
     end
    end
    return actualCover(spec,actor)
   end
   ctx.damageActor=function()return 0 end
   local insideMoon=mfx.inside
   local moonMasks={}
   mfx.inside=function(_,zone)
    local id=table.concat({zone.lo,zone.hi,zone.y,zone.h},',')
    if not moonMasks[id] then
     -- Foot-point test: the authored tolerance below the visual band counts.
     -- Probe all visible rows/columns through the real inclusion function.
     local middle=(zone.lo+zone.hi)/2
     local probe={x=middle,y=zone.y-zone.h/2,hp=1}
     local lx,rx,ty,by
     for x=0,959 do
      probe.x=x+.5
      if insideMoon(probe,zone) then lx=lx or x;rx=x+1 end
     end
     probe.x=middle
     for y=0,539 do
      probe.y=y+.5
      if insideMoon(probe,zone) then ty=ty or y;by=y+1 end
     end
     moonMasks[id]=lx and ty and {lx,ty,rx-lx,by-ty} or {}
    end
    local row=moonMasks[id]
    if #row>0 then frame.hit[#frame.hit+1]=row end
    -- Follow the actual verdict branch to capture its coverAt predicate.
    return key=='WM08' and zone.lo==20 and zone.hi==940
   end
   local originalBox=up(moon.observe,'box')
   for i=1,100 do
    local name=debug.getupvalue(moon.observe,i)
    if name=='box' then
     debug.setupvalue(moon.observe,i,function(rect,z,active)
      local edges={}
      originalBox(function(x,y,w,h,...)
       rect(x,y,w,h,...)
       if w>0 and h>0 then edges[#edges+1]={x,y,w,h} end
      end,z,active)
      -- Bottom and side rails form the preview. Damage requires its top rail.
      local l,r,t,bottom
      local vertical,horizontal=0,0
      for _,d in ipairs(edges) do
       l=math.min(l or d[1],d[1]);r=math.max(r or d[1]+d[3],d[1]+d[3])
       t=math.min(t or d[2],d[2]);bottom=math.max(bottom or d[2]+d[4],d[2]+d[4])
       if d[4]>d[3] then vertical=vertical+1 else horizontal=horizontal+1 end
      end
      if vertical==2 and horizontal==(active and 2 or 1) then
       if key=='WM08' and not z.at then
        -- This is a safe outline. A 38x78 player must fit fully inside;
        -- compute protected foot positions from its rendered sides.
        if frame.shock then
         frame.damage[#frame.damage+1]={l+19,t+78,r-l-38,bottom-t-78,'safe'}
        end
       else
        local out=active and frame.damage or frame.warning
        out[#out+1]={l,t,r-l,bottom-t}
       end
      end
     end)
     break
    end
   end
   local w={primary=b}
   moon.spawn(s,w,spec)
   s.story={node=spec.node}
   ctx.drawTallerHumanArt=noop
   local tick=up(moon.finish,'tick')
   up(tick,'start')(s,w,spec,key)
   return function(t)
    s.t=t/60;frame={hit={},damage={},warning={}}
    if key=='WM08' then
     -- New test victim each tick keeps the once-per-cast ledger from hiding
     -- a live zone after its first hit. All coordinates remain unchanged.
     local actor=s.actors[1]
     s.actors[1]={hp=actor.hp,id=actor.id,x=actor.x,y=actor.y,ground=true}
    end
    if t>0 then tick(s,w,spec) end
    frame.observing=true
    frame.shock=key=='WM08' and w.cast and t>=m.windows[2][1] and t<m.windows[2][2]
    moon.observe({weeklyBoss={},draws={}},s,w,spec,'rect','standard')
    return t,frame.hit,frame.damage,frame.warning
   end,0,m.total
  end
  if key:sub(1,2)=='TS' then
   ctx.drawSurveyorArt=noop
   local surveyor=loadModule('weekly-surveyor')(ctx)
   local slot={primary=b,phase='combat'}
   b.hp,b.maxhp,b.x,b.y=spec.hp,spec.hp,spec.center,spec.floorY
   surveyor.spawn(s,slot,spec)
   slot.intro=0
   for stage,rotation in ipairs(spec.rotations) do
    for i,id in ipairs(rotation) do if id==key then slot.stage,slot.sequence=stage,i;break end end
   end
   -- Trace the comparisons executed inside finish, not the authoring zone table.
   -- Lua calls __lt(rhs,lhs) for >. Take the all-overlap branch; zero test HP
   -- prevents any mark, damage or immunity from masking a later active zone.
   local bounds={}
   local expression={}
   local function xy(axis,offset) return setmetatable({axis=axis,offset=offset},expression) end
   expression.__add=function(p,n) return xy(p.axis,p.offset+n) end
   expression.__sub=function(p,n) return xy(p.axis,p.offset-n) end
   expression.__lt=function(lhs,rhs)
    local lower=type(lhs)=='number'
    local p=lower and rhs or lhs
    local n=lower and lhs or rhs
    local edge
    if p.axis=='x' and lower and p.offset==10 then edge='left'
    elseif p.axis=='x' and not lower and p.offset==-10 then edge='right'
    elseif p.axis=='y' and lower and p.offset==0 then edge='top'
    elseif p.axis=='y' and not lower and p.offset==-50 then edge='bottom'
    else error('Unexpected Surveyor actor footprint comparison') end
    assert(bounds[edge]==nil,'Repeated half-plane before a complete hit rectangle')
    bounds[edge]=n
    if bounds.left and bounds.right and bounds.top and bounds.bottom then
     frame.hit[#frame.hit+1]={bounds.left,bounds.top,bounds.right-bounds.left,bounds.bottom-bounds.top}
     bounds={}
    end
    return true
   end
   local px,py=xy('x',0),xy('y',0)
   s.t=1/60
   surveyor.prepare(s,slot,spec)
   local duration=slot.cast.move.total
   return function(t)
    s.t=t/60;frame={hit={},damage={},warning={}}
    if t>1 then surveyor.prepare(s,slot,spec) end
    local tick=slot.cast.tick
    local x,y,hp=a.x,a.y,a.hp
    a.x,a.y,a.hp=px,py,0
    surveyor.finish(s,slot,spec)
    a.x,a.y,a.hp=x,y,hp
    assert(next(bounds)==nil,'Incomplete Surveyor hit rectangle')
    local f={weeklyBoss={},draws={}}
    surveyor.observe(f,s,slot,spec,'rect','standard')
    for _,d in ipairs(f.draws) do
     local dst=d.color=='#ff791858' and frame.damage or d.color=='#ffc55f26' and frame.warning
     if dst and d.kind=='rect' then dst[#dst+1]={d.x,d.y,d.w,d.h} end
    end
    return tick,frame.hit,frame.damage,frame.warning
   end,1,duration
  end
  if key:sub(1,2)=='LW' then
   ctx.drawLoomArt=noop
   local loom=loadModule('weekly-loom')(ctx)
   local slot={primary=b,phase='combat'}
   b.x,b.y=spec.center,spec.floorY
   loom.spawn(s,slot,spec)
   slot.intro=0
   spec.rotation={cardId}
   local broken=tonumber(key:match('%-break(%d)$'))
   return function(t)
    s.t=t/60
    frame={hit={},damage={},warning={}}
    loom.prepare(s,slot,spec,nil,1/60)
    local tick=slot.cast.tick
    if t==32 and broken then slot.shuttles[broken].hp=0 end
    loom.finish(s,slot,spec)
    local f={weeklyBoss={},draws={}}
    loom.observe(f,s,slot,spec,'rect','standard')
    for _,d in ipairs(f.draws) do
     local dst=d.color=='#fa839259' and frame.damage or d.color=='#ec8ba728' and frame.warning
     if dst and d.kind=='rect' then dst[#dst+1]={d.x,d.y,d.w,d.h} end
    end
    return tick,frame.hit,frame.damage,frame.warning
   end,1,m.total
  end
  if key=='WD03' then
   local w={primary=b,phase='combat'}
   dragon.spawn(s,w,spec)
   spec.opening={key};s.platforms=spec.platforms
   return function(t)
    frame={hit={},damage={},warning={}}
    s.t=t/60
    dragon.prepare(s,w,spec,nil,1/60)
    local actual=w.cast.tick
    dragon.finish(s,w,spec)
    local f={weeklyBoss={},draws={}}
    dragon.observe(f,s,w,spec,'rect','standard')
    for _,d in ipairs(f.draws) do
     if d.kind=='rect' and (d.color=='#51ddda44' or d.color=='#e3ffff22') then
      local dst=d.color=='#51ddda44' and frame.damage or frame.warning
      dst[#dst+1]={d.x,d.y,d.w,d.h}
     end
    end
    return actual,frame.hit,frame.damage,frame.warning
   end,1,m.total
  end
  if key=='WA10' then
   b.x=spec.center
   local w={primary=b,phase='combat',index=1,stage='P2',awakened=true,transitioned=true,hazards={}}
   -- Choose exactly this card through the production rotation selector.
   spec.rotation={key}
   return function()
    frame={hit={},damage={},warning={}}
    wolf.prepare(s,w,spec,nil,1/60)
    local t=w.cast.tick
    wolf.finish(s,w,spec)
    local f={draws={},weeklyBoss={}}
    wolf.observe(f,s,w,spec,'rect','standard')
    local function ring(color,out)
     -- The only vertical strokes of this colour are the two boundary pillars.
     -- Reject an open ring. Exclude the safe platform annotations above the ring.
     local walls={}
     for _,d in ipairs(f.draws) do
      if d.color==color and d.kind=='rect' and d.h>d.w then walls[#walls+1]=d end
     end
     if #walls~=2 then return end
     local top=walls[1].y
     local low=top+walls[1].h
     local upper,lower=0,0
     for _,d in ipairs(f.draws) do
      if d.color==color and d.kind=='rect' and d.w>d.h then
       if d.y==top then upper=upper+1 end
       if d.y>low-8 and d.y<low then lower=lower+1 end
      end
     end
     if upper<2 or lower<2 then return end
     local l=math.min(walls[1].x,walls[2].x)
     local r=math.max(walls[1].x+walls[1].w,walls[2].x+walls[2].w)
     out[1]={l,top,r-l,low-top}
     for _,d in ipairs(f.draws) do
      if d.color==color and d.kind=='rect' and d.y>=top and d.y<low then
       out[#out+1]={d.x,d.y,d.w,d.h}
      end
     end
    end
    ring('#ffd2a0',frame.damage);ring('#b9f4d9',frame.warning)
    return t,frame.hit,frame.damage,frame.warning
   end,1,m.total
  end
  local run={boss=b,age=0,stage=1,clock=0,phase='cast',status='fighting'}
  local c={key=key,data=m,owner=1,targetActor=a,target=a.x,t=0,serial=1,
    hit={projectiles={}},sparks={},shots={},damage=m.damage}
  run.cast=c
  M.plan(s,run,spec,c)
  return function(t)
   c.t=t;run.age=t;run.clock=t
   frame={hit={},damage={},warning={},camera=s.camera,output={draws={},endgameRun={}}}
   if t>0 then M.tick(s,run,spec,c) end
   captain.observe(frame.output,s,run,spec,'rect','standard')
   if m.projectile then
    for _,d in ipairs(frame.output.draws) do
     if d.kind=='rect' and d.color==M.edge and d.opacity==.83 then
      frame.damage[#frame.damage+1]={d.x+s.camera,d.y,d.w,d.h}
     elseif d.kind=='rect' and d.color==M.warning and d.opacity==.42 then
      frame.warning[#frame.warning+1]={d.x+s.camera,d.y,d.w,d.h}
     end
    end
   end
   return t,frame.hit,frame.damage,frame.warning
  end,0,m.total
 end
 return start
end
