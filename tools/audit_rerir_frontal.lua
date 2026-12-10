-- Replay starts through endgame actions. Positions and the chosen cast are fixed fixtures.
return function(C,G,M,view,levelXP)
 local move=M(C,G)
 local render=view(C,G,move)
 return function(key,bx,ax,route,reaction,lag,repeatEntry)
  local s=C.new(12)
  C.action(s,'story_start');C.grantExp(s,levelXP,'quest')
  C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
  C.enterStoryNode(s,'nod-stygian-hunt')
  local open='stygian_start:rerir:extreme:troupe'
  C.action(s,open)
  if repeatEntry then
   local previous=assert(s.endgameRun)
   -- Start from a last-hit fixture, then follow the ordinary reward and return actions.
   previous.stage,previous.phase=2,'ready'
   local boss=previous.boss
   boss.invulnerable,boss.noAutoTarget,boss.hp=false,false,1
   C.resolveCast(s,{id=1,key='normal',x=boss.x-41,y=boss.y,dir=1,range=125,limit=1,mult=1,
    element='physical',color='#fff3e2',gain=0,atk=1000,playerInputAt=s.t,startedAt=s.t})
   C.step(s,1/60,{})
   assert(previous.status=='clear' and s.endgame.stygian['rerir:extreme'].clears==1)
   C.action(s,'endgame_exit');assert(not s.endgameRun)
   C.action(s,open);assert(s.endgameRun~=previous and s.endgameRun.serial==0)
  end
  local r=assert(s.endgameRun);local b,a=r.boss,s.actors[1]
  s.actors[2].hp=0;b.x=bx
  a.x,a.y,a.vy,a.ground,a.inv=ax,480,0,true,0
  r.phase='cast';r.stage=key=='RR01' and 1 or 2
  local c=move.begin(s,r,key);r.cast=c
  local cue,lock,direction,firstHit=nil,nil,ax>=bx and 1 or -1,nil
  local total,damage=0,0
  for t=0,c.data.total_ticks-1 do
   if not cue and #move.cues(r,c).areas>0 then
    local f={draws={},endgameRun={}}
    render(f,s,r,r.spec,'sprite','h64c32')
    for _,d in ipairs(f.draws) do
     if d.color=='#be4468' and (d.translucentFill or d.opacity==.7 or d.opacity==.91) then cue=t;break end
    end
   end
   if t==c.data.lock_ticks[1] then lock=c.dir end
   if lock then assert(c.dir==lock,'Facing switched after lock') end
   local dir=0
   if cue and t>=cue+reaction+lag then dir=route=='out' and direction or route=='cross' and -direction or 0 end
   local hp=a.hp
   C.step(s,1/60,{left=dir<0,right=dir>0})
   if hp>a.hp then total=total+1;damage=damage+hp-a.hp;firstHit=firstHit or t+1 end
   if r.cast~=c then break end
  end
  return cue,c.data.lock_ticks[1],lock,c.windows[1].first,firstHit,total,damage
 end
end
