-- Host-only probes for Doctor False Moon WM09-WM18. Production modules receive a
-- private context: only actor damage, body art and the scene registry are stubbed.
-- Hit geometry is captured from the real M.inside calls (before the once-per-cast
-- ledger), the drawing from the real observe() box() strokes.
return function(C, loadModule)
 local function noop() end
 local function up(fn,key)
  for i=1,100 do
   local k,v=debug.getupvalue(fn,i)
   if k==key then return v end
   if not k then break end
  end
  error('Missing runtime upvalue '..key)
 end
 local frame
 local scenes
 local current
 local ctx=setmetatable({
  combatEvent=function(s,key) s.events[#s.events+1]={key=key} end,
  damageActor=function() return 0 end,
  -- The scene registry belongs to the story host. Record the request only.
  moveWeeklyScene=function(s,id,spawn) scenes[#scenes+1]={id,spawn};s.story.node=id;return true end,
  clearWeeklySceneCasts=noop,drawTallerHumanArt=noop,onPlayerMotion=noop,
  -- The story host would resolve the slot from the node; this probe owns one slot.
  currentWeeklyBoss=function() return current[1],current[2] end,
 },{__index=C})
 local mfx=loadModule('weekly-false-moon-attacks')(ctx)
 local moon=loadModule('weekly-false-moon')(ctx,mfx)
 local insideMoon=mfx.inside
 local masks={}
 mfx.inside=function(_,zone)
  local id=table.concat({zone.lo,zone.hi,zone.y,zone.h},',')
  if not masks[id] then
   -- Probe every column/row through the real inclusion predicate (foot point).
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
   masks[id]=lx and ty and {lx,ty,rx-lx,by-ty} or {}
  end
  if #masks[id]>0 then frame.hit[#frame.hit+1]=masks[id] end
  -- Never report contact: every tick of an open window keeps submitting.
  return false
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
    -- Bottom and side rails form the preview; the active state adds the top rail.
    local l,r,t,bottom
    local vertical,horizontal=0,0
    for _,d in ipairs(edges) do
     l=math.min(l or d[1],d[1]);r=math.max(r or d[1]+d[3],d[1]+d[3])
     t=math.min(t or d[2],d[2]);bottom=math.max(bottom or d[2]+d[4],d[2]+d[4])
     if d[4]>d[3] then vertical=vertical+1 else horizontal=horizontal+1 end
    end
    if vertical==2 and horizontal==(active and 2 or 1) then
     local out=active and frame.damage or frame.warning
     out[#out+1]={l,t,r-l,bottom-t}
    end
   end)
   break
  end
 end
 local tick=up(moon.finish,'tick')
 local begin=up(tick,'start')

 -- case: '<MOVE>-L|R[-branch]'. Returns tick fn, first, last, info.
 return function(spec,case,dir)
  local move,branch=case:match('^(WM%d%d)%-[LR]%-?(.*)$')
  assert(move,'bad case '..case)
  scenes={}
  local a={hp=100,maxhp=100,id=1,x=dir==-1 and 272 or 688,y=480,ground=true,lock=0,
   dir=dir==-1 and -1 or 1}
  local ally={hp=100,maxhp=100,id=3,x=a.x,y=480,ground=true,lock=0,dir=a.dir}
  local b={x=480,y=480,id=2,dir=-1,hp=spec.hp,maxhp=spec.hp}
  local s={t=0,active=1,camera=0,actors={a,ally},events={},enemies={},story={node=spec.node},hits=0,damage=0}
  local w={primary=b}
  current={w,spec}
  moon.spawn(s,w,spec)
  s.enemies[1]=b
  local away=a.x<b.x and -1 or 1
  local actions={}
  local first,last=0,nil
  local parent=move
  if move=='WM12' then parent=branch=='wm10' and 'WM10' or 'WM09' end
  if move=='WM09' or move=='WM10' or move=='WM12' then
   a.dir=(parent=='WM10' and branch=='violate-facing' or move=='WM12' and parent=='WM10') and -away or away
   if parent=='WM09' and (branch=='violate' or move=='WM12') then
    -- A new walk inside [120,420) breaks the stop rule; the body moves away.
    actions[200]=function() a.x=a.x+away*40;ctx.onPlayerMotion(s,a,'walk',s.t,away) end
   elseif parent=='WM10' and branch=='violate-turn' then
    actions[250]=function() ctx.onPlayerMotion(s,a,'walk',s.t,-away) end
   end
   if move=='WM12' then
    -- After the ring appears (t420) the owner walks; the strike locks at t456.
    actions[430]=function() a.x=a.x+away*60 end
    first=420
   end
   begin(s,w,spec,parent)
   last=spec.moves[parent].total
  elseif move=='WM11' then
   begin(s,w,spec,'WM11');last=spec.moves.WM11.total
  elseif move=='WM13' then
   begin(s,w,spec,'WM13');last=spec.moves.WM13.total
   if branch=='enter' then
    -- Stand in the opened rift and confirm (solo vote): WM14 starts 90 ticks later.
    actions[130]=function() a.x=spec.rift.x;moon.interact(s,w,spec,'encounter_interact') end
    last=130+spec.moves.WM13.confirmation_ticks
   end
  elseif move=='WM14' then
   begin(s,w,spec,'WM14');last=spec.moves.WM14.total
  elseif move=='WM15' then
   s.story.node=spec.innerNode
   begin(s,w,spec,'WM15');last=spec.moves.WM15.total
   if branch=='kill' then
    -- Mirror contact()'s defeat branch for shadow 2 before its first wave (t192).
    actions[150]=function()
     local e=w.shadows[2];e.hp=0;e.invulnerable=true;w.defeated[e.id]=true;w.innerCount=w.innerCount+1
    end
   elseif branch=='exit' then
    actions[400]=function() a.x=spec.rift.exitX;moon.interact(s,w,spec,'encounter_interact') end
    last=400
   end
  elseif move=='WM16' then
   s.story.node=spec.innerNode
   if branch=='settle' then w.innerCount=2 end
   begin(s,w,spec,'WM16');last=spec.moves.WM16.total
  elseif move=='WM17' then
   -- The real trigger path: a reserved single loss starts WM17 from the idle tick.
   b.hp=spec.hp-900;w.rewindLoss=900;w.rest=0
   tick(s,w,spec)
   assert(w.cast and w.cast.key=='WM17')
   last=spec.moves.WM17.total
  elseif move=='WM18' then
   -- Name-only management item: no cast of its own (total=nil). Replay the scene
   -- handling it names: WM14 entry -> WM15 -> exit vote -> WM16 return.
   assert(spec.moves.WM18.total==nil)
   begin(s,w,spec,'WM14')
   local exitAt=spec.moves.WM14.total+1
   actions[exitAt]=function() a.x=spec.rift.exitX;moon.interact(s,w,spec,'encounter_interact') end
   last=exitAt+spec.moves.WM16.total
  else error('unsupported '..case) end
  local function advance(t)
   s.t=t/60
   if actions[t] then actions[t]() end
   tick(s,w,spec)
  end
  for t=1,first do frame={hit={},damage={},warning={}};advance(t) end
  local info={}
  return function(t)
   frame={hit={},damage={},warning={}}
   if t>first then advance(t) end
   s.t=t/60
   moon.observe({weeklyBoss={},draws={}},s,w,spec,'rect','standard')
   info.cast=w.cast and w.cast.key or false
   info.castTick=w.cast and w.cast.t or false
   return t,frame.hit,frame.damage,frame.warning
  end,first,last,function()
   local keys={}
   for _,e in ipairs(s.events) do keys[#keys+1]=e.key end
   local record=w.cast and w.cast.players and w.cast.players[s]
   return {events=keys,scenes=#scenes,epoch=w.epoch,stage=w.stage,innerCount=w.innerCount,
    finalCast=info.cast,finalTick=info.castTick,actorX=a.x}
  end
 end
end
