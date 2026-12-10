return function(C,xp,key,side,reaction,lag,mode,geometry,capture)
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,xp,'quest')
 C.enterStoryNode(s,'snezhnaya-hub');C.action(s,'story_accept:stygian-ronova-commission')
 C.enterStoryNode(s,'sne-stygian-last-gate');C.action(s,'stygian_start:ronova:extreme:troupe')
 local r=s.endgameRun
 local a=s.actors[s.active]
 a.x,a.y,a.vy,a.ground=r.boss.x+side*90,r.spec.arena.floor,0,true
 r.phase,r.rest,r.protected='ready',0,0
 if key=='RN08' then r.stage=4
 else
  for stage,order in ipairs(r.orders) do
   for i,id in ipairs(order) do if id==key then r.stage,r.index,r.finaleSeen=stage,i,true;break end end
   if r.orders[r.stage][r.index]==key then break end
  end
 end
 C.step(s,1/60,{})
 local c=r.cast;assert(c.key==key,c.key..'!='..key)
 local trace,damage={},{}
 local before=a.hp
 local hp0=a.hp
 local stop=key=='RN08' and 251 or c.stop-1
 for t=0,stop do
  if r.cast~=c then break end
  if geometry then
   C.frame(s,'sprite','h64c32')
   if capture and t==({RN01=100,RN10=155,RN08=130})[key] then capture(C.frame(s,'rect','h48c32')) end
   trace[#trace+1]={t,c.auditSegments or {},c.auditDraw or {}}
  end
  if a.hp~=before then damage[#damage+1]={t,a.hp,before-a.hp};before=a.hp end
  local input={}
  if mode~='idle' and t>=reaction+lag then
   input.left=side<0;input.right=side>0
   if mode=='hold-jump' then input.jump=true end
   if mode=='cross-walk' then input.left=side>0;input.right=side<0 end
   if mode=='cross-dodge' then
    input.left=side>0;input.right=side<0
    if t==reaction+lag or (key=='RN10' and t==114+reaction+lag) then C.action(s,'dodge') end
   end
   if mode=='aim-dodge' then
    input.left=side>0;input.right=side<0
    -- Give the movement key a frame to set facing before committing the dodge.
    if t==reaction+lag+1 then C.action(s,'dodge') end
   end
   if mode=='jump' then input.jump=(t-reaction-lag)%48==0 end
  end
  C.step(s,1/60,input)
 end
 return {trace=trace,hits=damage,hp=before,hp0=hp0,dir=c.dir,ticks=c.t,x=a.x,y=a.y}
end
