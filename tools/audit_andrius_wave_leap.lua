return function(C, checkpoint, id, x, high, reaction, lag, sample, route)
 local s=C.restore(checkpoint,16)
 C.enterStoryNode(s,'andrius-wolf-ring')
 local w,spec=C.currentWeeklyBoss(s)
 w.phase,w.stage,w.index,w.cast='combat','P2',id=='WA07' and 1 or 8,nil
 w.awakened,w.transitioned=true,true; w.primary.x=480
 local a=s.actors[1]
 s.active=1;s.actors[2].hp=0
 a.x,a.y,a.ground,a.hp,a.inv=x,high and spec.platforms[2].y or 480,true,a.maxhp,0
 local cue,command,target,range,ready
 local hits={}
 for f=1,(id=='WA07' and 170 or 122) do
  if not cue then
   local frame=C.frame(s,'sprite','foreground')
   local lo,hi
   for _,d in ipairs(frame.draws) do
    if d.kind=='rect' and d.color=='#74ddff' and d.h==3 and d.w==9 and d.y==(id=='WA07' and 478 or 476) and d.x>=0 and d.x<960 then
     lo=math.min(lo or d.x,d.x);hi=math.max(hi or d.x+9,d.x+9)
    end
   end
   if lo then
    cue=f;range={lo,hi}
    local left,right=lo-28,hi+28
    target=(left>=20 and (right>940 or math.abs(left-a.x)<math.abs(right-a.x))) and left or right
   end
  end
  local input={}
  if cue and route~='still' and f>=cue+reaction+lag+sample then
   if not command then
    command=f;ready=(a.cd.dodge or 0)<=0
    if route=='jump' or route=='shelter' then C.action(s,'jump')
    elseif route=='dodge' then C.action(s,'dodge') end
   end
   input.left=a.x>target+3;input.right=a.x<target-3
   if (route=='jump' or route=='shelter') and f-command<36 then input.jump=true end
   if route=='shelter' then input.left=false;input.right=false end
  end
  local hp=a.hp
  C.step(s,1/60,input)
  if a.hp<hp then hits[#hits+1]={f=f,damage=hp-a.hp,x=a.x,y=a.y} end
 end
 assert(cue and w.cast and w.cast.move.id==id)
 return {move=id,x=x,high=high,reaction=reaction,lag=lag,sample=sample,route=route,cue=cue,input=command,range=range,target=target,dodgeReady=ready,hits=hits}
end
