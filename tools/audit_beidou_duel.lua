return function(C,exp)
 local M={}
 local function step(s,input) C.step(s,1/60,input or {}) end
 local function untilPhase(s,fn)
  for i=1,480 do if fn() then return end;step(s) end
  error('duel phase timeout')
 end
 function M.start(mode,key,dir,edge,ally)
  local s=C.new(16)
  C.action(s,'story_start')
  if C.setContentLevelCap then C.setContentLevelCap(s,200) end
  C.grantExp(s,exp[mode],'quest')
  C.enterStoryNode(s,'liyue-harbor');C.action(s,'story_accept:stygian-beidou-commission')
  C.enterStoryNode(s,'liyue-stygian-deck');C.action(s,'stygian_start:beidou:'..mode..':troupe')
  local run=assert(s.endgameRun,mode);local b,a=run.boss,s.actors[1]
  assert(run.rules.id==mode)
  if not ally then s.actors[2].hp=0 else s.holdAllyFire=true end
  untilPhase(s,function()return b.phase=='guard'end)
  local setter=key=='feint' or key=='wakeOver' or key=='overhead'
  local openGuard=key=='quiet' or key=='baited' or key=='wakeBait'
  b.phase,b.span,b.tick,b.turn='approach',88,0,openGuard and 1 or setter and 4 or 2
  b.x=edge and (dir>0 and 824 or 136) or 480
  a.x,a.y,a.ground,a.dir=b.x+dir*62,480,true,-dir
  s.actors[2].x=b.x+dir*108
  if key=='feint' then b.hp=math.floor(b.maxhp*.5) end
  step(s)
  if openGuard then
   assert(b.phase=='guard')
   if key~='quiet' then assert(C.attack(s,a,'normal')) end
   untilPhase(s,function()return b.phase=='tell'end)
   assert(b.move.key==(key=='quiet' and 'quiet' or 'baited'))
  end
  if key=='feint' then
   assert(b.phase=='feint')
  elseif key=='wakeBait' or key=='wakeOver' then
   assert(b.move.key==(key=='wakeBait' and 'baited' or 'overhead'))
   untilPhase(s,function()return b.phase=='tell' and b.move.key=='wake'end)
  else assert(b.phase=='tell' and b.move.key==key) end
  assert(b.tick==0)
  a.inv=0 -- Each isolated cast starts without damage immunity from an earlier cast.
  return s,run,b,a
 end
 function M.route(mode,key,dir,edge,reaction,delay,policy)
  local s,r,b,a=M.start(mode,key,dir,edge,false)
  local m=b.move
  if key=='feint' then
   local original=m.mark
   for i=1,b.span do step(s,{left=dir>0,right=dir<0}) end
   assert(b.phase=='tell' and b.move.key=='overhead' and b.move~=m)
   m=b.move
  end
  local delayTicks=reaction+delay
  local lo,hi=m.lo,m.hi
  local dest=math.abs(a.x-(lo-8))<math.abs(a.x-(hi+8)) and lo-8 or hi+8
  local first=b.span+7
  local before=a.hp;local events={};local peak=0
  for t=0,first+6 do
   local input={}
   if t>=delayTicks then
    if policy=='walk' or policy=='walkJump' then input.left=a.x>dest+1;input.right=a.x<dest-1 end
    if (policy=='jump' or policy=='walkJump') and t==math.max(delayTicks,first-19) then C.action(s,'jump') end
    if policy=='jump' or policy=='walkJump' then input.jump=t>=math.max(delayTicks,first-19) end
    if policy=='dodge' and t==math.max(delayTicks,first-6) then C.action(s,'dodge') end
   end
   local hp=a.hp;step(s,input)
   if a.hp<hp then events[#events+1]={t+1,hp-a.hp} end
   peak=math.max(peak,480-a.y)
  end
  return {mode,key,dir,edge,reaction,delay,policy,first,before,a.hp,events,lo,hi,dest,peak}
 end
 return M
end
