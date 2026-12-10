-- Start each authored cast in the live extreme duel and advance with normal walking inputs.
return function(C,moveFactory,G,threshold)
 local M=moveFactory(C,G)
 return function(key,variant,side,cue,reaction,lag,route)
  local s=C.new(12)
  C.action(s,'story_start');C.grantExp(s,threshold,'quest')
  C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
  C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:extreme:troupe')
  local run=assert(s.endgameRun);assert(run.rules.id=='extreme')
  local b,a=run.boss,s.actors[1]
  s.actors[2].hp=0
  b.x=480;b.y=480
  a.x,a.y,a.vy,a.ground,a.inv=480+side*80,480,0,true,0
  run.stage=tonumber(key:sub(3))<6 and 1 or 2
  run.phase=key=='RR05' and 'fog' or 'cast'
  if key=='RR05' then run.fog={attempt=1,ward=2} end
  local c=M.begin(s,run,key,variant)
  run.cast=c
  local hits,parts={},{}
  for t=0,c.data.total_ticks-1 do
   local input={}
   if t>=cue+reaction+lag then
    if route=='out' or route=='cross' then
     local d=route=='out' and side or -side
     input.left,input.right=d<0,d>0
    elseif route=='lights' then
     local target=nil
     for _,p in ipairs(c.pickups) do if not p.owner then target=p;break end end
     if target then
      local dx=target.x-a.x
      input.left,input.right=dx< -2,dx>2
      input.jump=target.y<400 and math.abs(dx)<100
      if input.jump and a.ground and a.y>440 then C.action(s,'jump') end
      if target.y>400 and a.ground and a.y<450 then C.action(s,'drop') end
     end
    elseif route=='lamp' and t>=84+reaction+lag then C.action(s,'encounter_interact') end
   end
   local hp=a.hp
   C.step(s,1/60,input)
   if hp>a.hp then hits[#hits+1]={t+1,hp-a.hp,a.x,a.y} end
   if c.collected and c.collected>#parts then parts[#parts+1]=t+1 end
   if run.cast~=c or run.status~='fighting' then break end
  end
  return hits,parts,c.burst and c.burst.complete or false
 end
end
