-- Drive only normal movement keys after the visible lock, shadow or open gate.
return function(ctx,C,xp,key,start,side,reaction,delay,policy,full,save)
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,xp,'quest')
 C.enterStoryNode(s,'snezhnaya-hub');C.action(s,'story_accept:stygian-ronova-commission')
 C.enterStoryNode(s,'sne-stygian-last-gate');C.action(s,'stygian_start:ronova:extreme:troupe')
 if side==2 then C.action(s,'swap') end
 local r=s.endgameRun;local a=s.actors[s.active]
 a.x,a.y,a.vy,a.ground=start,r.spec.arena.floor,0,true
 r.phase,r.rest,r.protected='ready',0,0;r.stage=key=='RN05' and 2 or 4
 if r.stage==2 then for i,v in ipairs(r.orders[2]) do if v==key then r.index=i;break end end end
 C.step(s,1/60,{})
 local c=r.cast;assert(c.key==key and c.t==0)
 local last=key=='RN05' and 252 or 1134
 local snap=key=='RN05' and {[0]=true,[41]=true,[42]=true,[131]=true,[132]=true,[137]=true,[138]=true}
   or {[252]=true,[611]=true,[612]=true,[839]=true,[840]=true,[846]=true}
 local eyeColors={['#702b46']=true,['#f093a4']=true,['#ffdae0']=true,['#fff6d9']=true,['#ffb6b8']=true}
 local timeline,steps,events={},{},{}
 local found,goal,ready=0,nil,0;local clicked=false;local safeAt=nil;local verdictTick=key=='RN05' and 132 or 840
 for t=0,last do
  if r.cast~=c then break end
  local input={};local f,v
  if full or c.t==42 or c.t==252 or c.t==612 or c.t==840 then
   f=C.frame(s,'sprite','h64c32');v=f.endgameRun
  end
  if policy~='idle' then
   if key=='RN05' then
    if policy=='tracking' and c.t<42 then input.right=true end
    if c.t==42 then goal=c.mark+(c.mark<480 and 80 or -80);ready=c.t+reaction+delay end
   elseif c.t>=252 and c.t<612 then
    if not clicked or c.found>found then
     found=c.found;clicked=true;goal=nil;local distance=1e9
     for _,p in ipairs(c.shadows) do
      if not p.taken and p.sole==r.spec.arena.floor and math.abs(p.x-a.x)<distance then goal=p.x;distance=math.abs(goal-a.x) end
     end
     if found>=2 then
      goal=nil
      if policy=='cross' then
       local gates=r.spec.arena.gateX
       for i=2,#gates do
        local mid=(gates[i-1]+gates[i])/2
        if not goal or math.abs(mid-a.x)<math.abs(goal-a.x) then goal=mid end
       end
      end
     end
     ready=c.t+reaction+delay
    end
   elseif c.t==612 then
    goal=c.gateX
    if policy=='outside' and goal then goal=goal+(goal<480 and 140 or -140) end
    ready=c.t+reaction+delay
   end
   if goal and c.t>=ready and math.abs(goal-a.x)>8 then input.left=a.x>goal;input.right=a.x<goal end
   if not safeAt and key=='RN05' and c.t>=42 and math.abs(c.mark-a.x)>.3*r.spec.arena.unit+14 then safeAt=c.t end
   if not safeAt and key=='RN08' and c.t>=612 and c.gateX and math.abs(c.gateX-a.x)<=.7*r.spec.arena.unit then safeAt=c.t end
  end
  if c.t==verdictTick or c.t==verdictTick+1 then
   steps[#steps+1]={tick=c.t,actor=s.active,hp1=s.actors[1].hp,hp2=s.actors[2].hp,found=c.found,gate=c.gateX}
  end
  if full then
   local row={tick=c.t,actor=s.active,x=a.x,y=a.y,hp1=s.actors[1].hp,hp2=s.actors[2].hp,
     boss=r.boss.hp,life=r.life,mark=c.mark,found=c.found,gate=c.gateX,inside=v.gate and v.gate.inside or false,
     areas=v.areas,shots={},gateFill=0,eye=0,draw=0,existing=0}
   for _,p in ipairs(c.shots)do row.shots[#row.shots+1]={p.x,p.y,p.dx,p.dy,p.radius} end
   for _,d in ipairs(f.draws)do
    local area=v.areas and v.areas[1]
    if key=='RN05' and area and eyeColors[d.color] and d.kind=='rect' and d.y>=area.top and d.y<=area.top+44 then
     assert(d.x>=area.left and d.x+d.w<=area.right and d.y+d.h<=area.bottom,'eye outside lane')
     row.eye=row.eye+1
    elseif key=='RN08' and v.gate and d.kind=='rect' and d.h==101 and d.opacity==.13 and math.abs(d.x-(v.gate.x-v.gate.width+3))<.01 then
     row.gateFill=row.gateFill+1
    else
     -- Digest ordered, existing world draw geometry and color, including the floor and gate.
     local cmd=table.concat({d.kind,d.x or 0,d.y or 0,d.w or 0,d.h or 0,d.color or '',d.opacity or 1,d.text or '',d.rotation or 0},'|')
     local hash=row.existing
     for i=1,#cmd do hash=(hash*31+cmd:byte(i))%2147483647 end
     row.existing=hash;row.draw=row.draw+1
    end
   end
   if save and snap[c.t] then save(c.t,f,row) end
   timeline[#timeline+1]=row
  end
  if c.t>=verdictTick+1 and not full then break end
  if r.status~='fighting' then break end
  C.step(s,1/60,input)
 end
 for _,e in ipairs(s.events)do if e.cast==c.serial then events[#events+1]={e.tick,e.kind,e.amount,e.actor} end end
 return {timeline=timeline,impact=steps,events=events,safeAt=safeAt,gate=c.gateX,found=c.found,stop=c.stop,terminalTick=c.t,
   hp1=s.actors[1].hp,hp2=s.actors[2].hp,verdict=c.finalVerdict}
end
