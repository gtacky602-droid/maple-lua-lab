-- Probe the shipped controller. Each entry starts a fresh arena with one active actor.
return function(C, controller)
 local function arena(side)
  local s=C.new(12)
  C.action(s,'story_start')
  C.enterStoryNode(s,'inazuma-town')
  C.enterStoryNode(s,'signora-ten-shrine-arena')
  local w,spec=C.currentWeeklyBoss(s)
  assert(w and spec.controller=='signora')
  local a=s.actors[1]
  s.actors[2].hp=0
  a.x,a.y,a.hp,a.maxhp,a.ground,a.inv=side<0 and 383 or 577,480,1000,1000,true,0
  return s,w,spec,a
 end
 local function openSeal(s,w,a)
  a.x,a.dir,a.lock,a.cd.normal=w.primary.x-48,1,0,0
  a.atk=10000
  assert(C.attack(s,a,'normal') and w.stage=='seal')
  a.atk=1
 end
 local function advance(s,w,spec)
  s.t=s.t+1/60
  controller.finish(s,w,spec,1/60)
 end
 local function picture(s,w,spec)
  local f={draws={},weeklyBoss={}}
  controller.observe(f,s,w,spec,'sprite','h64c32')
  local mark,active={},{}
  local teleport=false
  for _,d in ipairs(f.draws) do
   if d.kind=='rect' then
    local role
    if d.color=='#ffe8ae' or d.color=='#ffdf83' then role=mark end
    if d.color=='#ff875c' or d.color=='#f68053' then role=active end
    if role then role[#role+1]={d.x+s.camera,d.y,d.w,d.h} end
    if d.color=='#fff0ad' and d.w==76 and d.h==6 then teleport=true end
   end
  end
  return {warning=mark,active=active,teleport=teleport,move=f.weeklyBoss.move,phase=f.weeklyBoss.signoraStage}
 end
 local function frames(key,side,visit)
  local s,w,spec,a=arena(side)
  if key=='WS05.pyro' then
   w.stage,w.primary.hp='pyro',spec.pyroHp
   for i,id in ipairs(spec.orders[2]) do if id==key then w.index=i end end
   w.rest=0
   advance(s,w,spec)
   assert(w.cast and w.cast.key==key)
  else
   openSeal(s,w,a)
   a.x=side<0 and 383 or 577
   if key=='WS09' then
    for _=1,spec.seal.opening do advance(s,w,spec) end
    assert(w.seal.openedAt)
    w.seal.hp=1
    local cast={id=501,playerInputAt=s.t}
    assert(w.primary.onCastContact(s,cast,w.primary,1,'#fff','pyro'))
    assert(w.stage=='transform')
   else assert(key=='WS08') end
  end
  local rows={}
  local total=key=='WS08' and 310 or spec.moves[key].total
  local initial=a.hp
  for t=0,total do
   if t>0 then advance(s,w,spec) end
   local row=picture(s,w,spec)
   row.tick=t;row.hp=a.hp;row.bossInvulnerable=w.primary.invulnerable
   rows[#rows+1]=row
   if visit then visit(t,s) end
  end
  return rows,initial
 end
 local function contact(side,tick,dx,height)
  local s,w,spec,a=arena(side)
  openSeal(s,w,a)
  local center=side<0 and 383 or 577
  for t=1,tick do
   a.x=t==tick and center+dx or center+75*side
   a.y=t==tick and height or spec.floorY
   a.inv=0
   advance(s,w,spec)
  end
  return 1000-a.hp
 end
 local function route(side,offset,reaction,delay,firstVisible)
  local s,w,spec,a=arena(side)
  openSeal(s,w,a)
  a.x=(side<0 and 383 or 577)+offset
  a.y,a.vy,a.vx,a.ground=spec.floorY,0,0,true
  local direction=offset==0 and side or (offset<0 and -1 or 1)
  local hp,hits=a.hp,{}
  for t=1,310 do
   local walk=reaction>=0 and t>firstVisible+reaction+delay
   C.step(s,1/60,{left=walk and direction<0,right=walk and direction>0})
   assert(w.stage=='seal')
   if a.hp<hp then hits[#hits+1]={t,hp-a.hp,a.x,a.y} end
   hp=a.hp
  end
  return {side=side,offset=offset,reaction=reaction,delay=delay,hits=hits,finishX=a.x}
 end
 local function changingSide(side)
  local s,w,spec,a=arena(side)
  openSeal(s,w,a)
  local observations={}
  for t=1,666 do
   local cycle=t%360
   -- Cross the middle once before the lock and once immediately afterwards.
   local flip=cycle>=234 and cycle<=240
   a.x=480+110*(flip and -side or side)
   advance(s,w,spec)
   if cycle>=226 and cycle<=307 then
    local f=picture(s,w,spec)
    observations[#observations+1]={t,f.warning,f.active}
   end
  end
  return observations
 end
 return frames,contact,route,changingSide
end
