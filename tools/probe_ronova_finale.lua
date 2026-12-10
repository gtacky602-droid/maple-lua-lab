return function(C,xp,start,policy,reaction,delay,offset,height,full,save)
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,xp,'quest')
 C.enterStoryNode(s,'snezhnaya-hub');C.action(s,'story_accept:stygian-ronova-commission')
 C.enterStoryNode(s,'sne-stygian-last-gate');C.action(s,'stygian_start:ronova:extreme:troupe')
 local r=s.endgameRun
 local a=s.actors[s.active]
 local floor=r.spec.arena.floor
 a.x,a.y,a.vy,a.ground=start,floor,0,true
 r.stage,r.phase,r.rest,r.protected=4,'ready',0,0
 C.step(s,1/60,{})
 local c=r.cast;assert(c.key=='RN08')
 local seen,goal,reactAt=-1,nil,nil
 local frames,life,markers={},{},{}
 local previous,healthHash=nil,0
 local verdict0,verdict1=nil,nil
 local stop,minimum,maximum=c.stop,r.spec.arena.left,r.spec.arena.right
 local radius=.7*r.spec.arena.unit
 local function nearest()
  local g,distance=nil,1e9
  for _,p in ipairs(c.shadows) do
   if not p.taken and p.sole==floor and math.abs(p.x-a.x)<distance then g,distance=p.x,math.abs(p.x-a.x) end
  end
  return g
 end
 local injected=false
 for wallTick=0,stop+600 do
  local t=c.t
  if r.cast~=c then break end
  local input={}
  a=s.actors[s.active]
  if policy~='idle' and policy~='prior' and policy~='dodge' and policy~='wipe' then
   if t>=252 and t<612 and c.found~=seen then
    seen=c.found;goal=seen<(policy=='one' and 1 or 2) and nearest() or nil;reactAt=t+reaction+delay
   elseif t==612 then
    goal=c.gateX
    if goal and policy=='outside' then goal=goal+(goal<480 and 125 or -125) end
    reactAt=t+reaction+delay
   end
   if goal and t>=reactAt and math.abs(goal-a.x)>5 then input.left=a.x>goal;input.right=a.x<goal end
  end
  if t==838 and policy=='dodge' then C.action(s,'dodge') end
  if t==450 and policy=='prior' then a.hp=0 end
  if t==450 and policy=='wipe' and not injected then injected=true;for _,actor in ipairs(s.actors) do actor.hp=0 end end
  local gateIndex=tonumber(policy:match('^boundary(%d+)$'))
  if t==611 and gateIndex then
   a.x,a.y,a.vy,a.ground=r.spec.arena.gateX[gateIndex],floor,0,true
   input={}
  end
  if t==839 and gateIndex then
   a.x,a.y,a.vy,a.ground=c.gateX+offset,floor-height,0,height==0
   input={}
  end
  if t==839 then verdict0={x=a.x,y=a.y,hp={s.actors[1].hp,s.actors[2].hp},active=s.active} end
  if t==840 then verdict1={x=a.x,y=a.y,hp={s.actors[1].hp,s.actors[2].hp},active=s.active} end
  local signature=table.concat({s.actors[1].hp,s.actors[2].hp,r.life,r.generation,c.found,c.gateX or 0,s.active,r.lamps},',')
  for i=1,#signature do healthHash=(healthHash*31+signature:byte(i))%2147483647 end
  if signature~=previous then life[#life+1]={t,signature};previous=signature end
  if full then
   local f=C.frame(s,'sprite','h64c32');local v=f.endgameRun
   local row={t=t,rail={},active={},legacy=false,gate=v.gate and v.gate.x or 0,inside=v.gate and v.gate.inside or false,
     x=a.x,found=c.found,gateX=c.gateX or 0,exempt=c.waived or c.downGeneration~=r.generation and (t<840 or c.finalVerdict=='prior-down'),
     wipe=r.wipe~=nil,show={},expect={}}
   for _,p in ipairs(c.shadows) do if not p.taken and t>=252 and t<612 and not c.waived and not r.wipe then row.expect[#row.expect+1]={p.id,p.x,p.y} end end
   for _,p in ipairs(v.shadows or {}) do row.show[#row.show+1]={p.id,p.x,p.y} end
   for _,d in ipairs(f.draws) do
    if d.kind=='rect' and d.y==floor-4 and d.h==4 and d.color=='#d44862' and d.opacity==.90 then row.rail[#row.rail+1]={d.x+s.camera,d.w} end
    if d.kind=='rect' and d.y==floor-8 and d.h==4 and d.color=='#ff91a8' then row.active[#row.active+1]={d.x+s.camera,d.w} end
    if d.kind=='rect' and d.y==floor-162 and d.h==155 and d.color=='#d44862' then row.legacy=true end
   end
   frames[#frames+1]=row
   if t==612 or t==839 or t==840 or t==841 or t==846 or t==stop-1 then markers[#markers+1]={t,v.hint,v.beat,v.phase} end
   if save and (t==839 or t==840 or t==841) then save(t,C.frame(s,'rect','h48c32')) end
  end
  C.step(s,1/60,input)
 end
 return {frames=frames,changes=life,hash=healthHash,marks=markers,found=c.found,verdict=c.finalVerdict,
  waived=c.waived or false,completed=r.cast~=c,stop=c.stop,left=minimum,right=maximum,radius=radius,
  before=verdict0,after=verdict1,gate=c.gateX or 0,gateSlots=r.spec.arena.gateX,dir=c.dir}
end
