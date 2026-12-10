return function(C, checkpoint, id, px, side, reaction, delay, route, cue, sampleLag)
 local s=C.restore(checkpoint,16)
 local a=s.actors[1]
 C.enterStoryNode(s,'andrius-wolf-ring')
 local w,spec=C.currentWeeklyBoss(s)
 w.phase='combat'
 w.stage='P1'
 w.primary.x=480
 w.index=id=='WA04' and 4 or 5
 w.cast=nil
 s.active=1
 s.actors[2].hp=0
 a.x,a.y,a.ground,a.dir=px,480,true,side
 a.inv=0
 a.hp=a.maxhp
 local red,first,firstDamage,actionAt,evadeAt,hurt,rect
 local startHP=a.hp
 local ex
 local function chooseDirection(left,right)
  local candidates={}
  if left-22>=20 then candidates[#candidates+1]=left-22 end
  if right+22<=940 then candidates[#candidates+1]=right+22 end
  table.sort(candidates,function(x,y)return math.abs(x-a.x)<math.abs(y-a.x) end)
  return candidates[1] and (candidates[1]>=a.x and 1 or -1) or side
 end
 for frame=1,123 do
  local c=w.cast
  local t=c and c.tick or 0
  local input={}
  if c and c.move.id==id then
   if c.left and not red then
    red=t
    rect={c.left,c.right}
    -- Match the actual rendered ice segments in the normal full Lua frame.
    local f=C.frame(s,'sprite','foreground')
    local count=0
    for _,d in ipairs(f.draws)do
     if d.kind=='rect' and d.color=='#74ddff' and d.y==476 and d.h==3 and d.x>=c.left-1 and d.x<c.right+1 then count=count+1 end
    end
    assert(count>0,'telegraph missing on lock frame')
   end
   if first==nil and (cue=='title' or red) then
    first=t
    if cue=='title' then assert(C.frame(s,'sprite','foreground').weeklyBoss.label==c.move.title) end
   end
   if first and t>=first+reaction+delay+(sampleLag or 0) and route~='still' then
    actionAt=actionAt or t
    if not ex then
     if c.left then ex=chooseDirection(c.left,c.right)
     else ex=a.x>=480 and 1 or -1 end
    end
    if route=='walk' or route=='walk-dodge' then input.left=ex<0;input.right=ex>0 end
    if route=='jump' then
     if t>=66 and not evadeAt then C.action(s,'jump');evadeAt=t end
     if evadeAt and t-evadeAt<=40 then input.jump=true end
    elseif route=='walk-dodge' and t>=78 and not evadeAt then
     C.action(s,'dodge');evadeAt=t
    end
   end
  end
  local hp=a.hp
  C.step(s,1/60,input)
  if a.hp<hp and not firstDamage then firstDamage=w.cast and w.cast.tick;hurt=hp-a.hp end
 end
 assert(first and red and w.cast and w.cast.move.id==id)
 return {id=id,px=px,side=side,cue=cue,sampleLag=sampleLag or 0,reaction=reaction,delay=delay,route=route,
         first=first,line=red,range=rect,actionAt=actionAt,evadeAt=evadeAt,firstDamage=firstDamage,damage=hurt or 0,before=startHP,after=a.hp}
end
