return function(C,G,M)
 local crimson,ink,pink,gold,pale='#be4468','#512639','#ff98bd','#ffe1a1','#fff3c8'
 local function paint(f,cam)
  return function(x,y,w,h,color,alpha,blend,rotation)
   if w<.1 or h<.1 then return end
   f.draws[#f.draws+1]={kind='rect',x=x-cam,y=y,w=w,h=h,color=color,opacity=alpha,
    translucentFill=blend,rotation=rotation}
  end
 end
 local function pixelsLine(rect,x0,y0,x1,y1,color,wide,alpha)
  local dx,dy=x1-x0,y1-y0
  local length=math.sqrt(dx*dx+dy*dy)
  rect(x0,y0,length,wide,color,alpha,false,math.atan(dy,dx))
 end
 local function ring(rect,x,y,rx,ry,color,alpha)
  for i=0,39 do
   local angle=math.pi*i/20
   rect(x+math.cos(angle)*rx,y+math.sin(angle)*ry,5,i%5==0 and 6 or 3,color,alpha)
  end
 end
 -- Key pose for each card stage (docs/stygian-motion-v1/RERIR.md P-keys; order-36 sheet).
 local function strikeAt(c,t,length,from,to)
  for _,w in ipairs(c.windows) do
   if not w.shot and w.sequence>=(from or 1) and w.sequence<=(to or 99) and t>=w.first and t<w.first+length then return true end
  end
 end
 local function keyPose(c,clear)
  if clear or not c or c.lamp then return 'idle' end
  local t,k=c.t,c.key
  if k=='RR01' then
   if t<18 then return 'idle' end
   if t<84 then return 'claw-raise' end
   if t<138 then return strikeAt(c,t,12,1,3) and 'claw-strike' or 'claw-raise' end
   return t<198 and 'kick' or 'idle'
  elseif k=='RR02' then
   return t<54 and 'claw-raise' or t<96 and 'lunge' or 'idle'
  elseif k=='RR03' then
   if t<24 then return 'idle' end
   if t<192 then
    for _,w in ipairs(c.windows) do if t>=w.first and t<w.first+12 then return 'claw-strike' end end
    return 'orb'
   end
   return 'idle'
  elseif k=='RR04' then
   return t<24 and 'idle' or t<66 and 'claw-raise' or t<84 and 'slam' or t<228 and 'orb' or 'idle'
  elseif k=='RR05' then
   return t<84 and 'idle' or t<132 and 'claw-raise' or t<144 and 'kick' or 'idle'
  elseif k=='RR06' then
   return t>=24 and t<156 and 'spear' or 'idle'
  elseif k=='RR07' then
   return t>=30 and t<120 and 'spear' or 'idle'
  elseif k=='RR08' and c.variant=='B' then
   if t<60 then return 'orb' end
   if t<72 then return 'claw-strike' end
   if t<132 then return 'orb' end
   if t<258 then return strikeAt(c,t,24) and 'slam' or 'claw-raise' end
   return 'idle'
  elseif k=='RR08' then
   return t<174 and 'orb' or t<210 and 'claw-raise' or t<240 and 'lunge' or 'idle'
  elseif c.path then
   -- The falling bands use fixed columns on either side, so no forward strike while hovering.
   if t<960 then return 'orb' end
   return t<1050 and 'spear' or t<1080 and 'slam' or 'idle'
  elseif k=='RR10' then
   return t<108 and 'idle' or t<150 and 'claw-raise' or t<162 and 'slam' or 'idle'
  elseif k=='RR11' then
   if t<24 then return 'idle' end
   if t<216 then return t>=60 and strikeAt(c,t,36) and 'slam' or 'claw-raise' end
   return c.variant=='first_after_fog' and t<288 and 'orb' or 'idle'
  elseif k=='RR12' then
   return t<36 and 'orb' or 'idle'
  end
  return 'idle'
 end
 local function actionPose(rect,b,c,stage)
  local armed=stage==2
  local active=false
  if c then
   for _,w in ipairs(c.windows) do
    if c.t>=w.first and c.t<math.min(w.last,w.first+7) then active=true;break end
   end
  end
  local startX=b.x+b.dir*25
  if armed then
   local startY=b.y-60
   local angle=c and c.path and -.68 or c and c.key=='RR07' and -.67 or active and -.18 or -.40
   local tipX,tipY=startX+b.dir*math.cos(angle)*97,startY+math.sin(angle)*123
   local backX,backY=startX-b.dir*math.cos(angle)*56,startY-math.sin(angle)*76
   pixelsLine(rect,backX,backY,tipX,tipY,'#281928',7)
   pixelsLine(rect,backX,backY+1,tipX,tipY+1,'#966486',3)
   local headX,headY=tipX+b.dir*23,tipY+math.sin(angle)*27
   pixelsLine(rect,tipX-b.dir*8,tipY+3,headX,headY,pink,10)
   pixelsLine(rect,tipX-b.dir*3,tipY+4,headX,headY,pale,3)
   rect(startX-3,startY-2,7,7,'#c8a198')
  elseif c and not c.lamp and c.t<c.data.recovery[1] and (c.key~='RR05' or c.t>=48) then
   local foot=c.key=='RR01' and c.t>=c.windows[4].first-18
   if foot then return end
   local sy=b.y-59
   for i=0,2 do
    local length=active and 28 or 12
    pixelsLine(rect,startX,sy+i*7,startX+b.dir*length,sy+i*7-9,active and pink or crimson,4,.88)
   end
  end
 end
 -- A single mark represents the next window even when future windows overlap.
 local function meleeMark(rect,c,entries)
  if c.key~='RR01' and c.key~='RR02' then return end
  local e=entries[1]
  if not e then return end
  local z=e.shape
  local dir=c.dir
  local width=math.floor(math.min(32,z.right-z.left-10))
  if width<18 then return end
  local x=dir>0 and z.left+5 or z.right-5
  local foot=c.key=='RR01' and e.index>=4
  local y=math.floor(foot and z.bottom-17 or z.top+(z.bottom-z.top)*.48)
  local color=e.active and '#ffa7ba' or '#bb475b'
  local function bar(u,dy,w,h)
   rect(math.floor(dir>0 and x+u or x-u-w),y+dy,w,h,color)
  end
  if foot then
   -- A low heel sweeps down, then skims the floor.
   bar(0,-8,5,6);bar(4,-4,6,6);bar(9,0,6,6)
   bar(14,4,width-15,4);bar(width-6,-2,5,7)
  else
   for i=0,2 do
    local reach=width-5*i
    bar(0,5*i,reach-6,2);bar(reach-7,5*i-2,6,3)
   end
  end
 end
 local function hint(run,c,progress)
  if run.phase=='enter' then return '狩人が間合いを測っている' end
  if run.phase=='interlude' then return '第一幕終了。長槍を構える' end
  if run.phase=='fog-entry' then return '足跡を探し、輪郭が赤くなったら灯を掲げる（H）' end
  if run.phase=='blessing' then return '月光の祝福' end
  if not c then return '次の構えを見る' end
  if c.key=='RR05' then
   if c.lamp then
    if c.t<c.lamp.at+12 then return '灯が霧を割る' end
    local result=run.fog.ward==0 and '結界が消えた' or '灯が通った'
    return string.format('%s。反撃の隙 %.1f秒',result,(c.lamp.stop-c.t)/60)
   end
   if c.t>=84 and c.t<132 then return '赤い輪郭が見えた。灯を掲げる（H）' end
   local attempt=run.lampAttempt
   local tryAt=(attempt and attempt.cast==c.serial and attempt.tick) or c.tryAt
   if tryAt and c.t-tryAt<32 then
    return tryAt<84 and 'まだ霧が濃い。赤い輪郭を待つ' or '灯の合図に間に合わなかった。次の足跡を探す'
   end
   return c.t<84 and '足跡が示す側を見て、灯の合図を待つ' or '蹴りの範囲から離れる'
  end
  if c.path and c.t<1080 then
   if progress.burstDamage then return 'レリルの着地を待つ' end
   if c.t<120 then return '上空の試練。淡金の光を三つ集める' end
   if c.t<960 then return progress.collected<3 and '上段はジャンプで登る。赤い落下帯を避ける' or '三つそろった。淡金の輪で最後の衝撃を防ぐ' end
   return progress.collected==3 and '淡金の輪で最終衝撃に備える' or 'レリルが最終衝撃を溜めている'
  end
  local recovery=c.stop or c.data.total_ticks
  if c.t>=c.data.recovery[1] then return string.format('反撃の隙 %.1f秒',(recovery-c.t)/60) end
  return c.title
 end
 local function fogDraw(rect,b,c,v,floor)
  if not c then return end
  if c.key~='RR05' then return end
  if c.lamp then
   local t=c.t-c.lamp.at
   if t<24 then
    local r=t*4+9
    ring(rect,b.x,b.y-51,r,r*.7,gold,math.max(.12,1-t/26))
   end
  else
   for i=3,1,-1 do
    local x=c.origin+(46+i*17)*c.dir
    if i<=1+math.floor(c.t/15) then
     rect(x,floor-9-i%2*6,5,9,gold,.87)
     rect(x-7,floor-10-i%2*6,4,6,gold,.87)
    end
   end
   local tip=c.origin+c.dir*50
   for i=0,4 do rect(tip+c.dir*i*4,floor-31+i*3,5,4,gold,.94) end
   if v.lampReady then ring(rect,b.x,b.y-52,37,57,pink,.85) end
  end
 end
 local markOffsets={{36,-125},{-36,-125},{65,-75},{-65,-75},{65,-40},{-65,-40},{65,-8},{-65,-8},{0,-158}}
 local markBridges={{9,8,5,4},{6,12,4,7},{19,8,5,4},{22,12,4,7},{10,24,12,4}}
 local markLights={{16,6},{6,22},{26,22}}
 local function protectionMark(f,s,a,c)
  -- Candidate centers are relative to the active owner's feet. Keep two pixels clear.
  local x,y=a.x-s.camera,a.y
  local obstacles={}
  local function block(l,t,r,b) obstacles[#obstacles+1]={l,t,r,b} end
  block(x-45,y-105,x+45,y+10)
  block(x-12,y-136,x+12,y-112)
  local function blockActor(p)
   if p.hp>0 then block(p.x-s.camera-38,p.y-95,p.x-s.camera+38,p.y+3) end
  end
  blockActor(s.actors[3-s.active])
  if s.coop then
   for _,m in ipairs(s.coop.members) do
    if m~=s.coopMember and m.online and C.sharesCoopField(m.state) then
     for _,p in ipairs(m.state.actors) do blockActor(p) end
     local p=m.state.actors[m.state.active]
     if p.hp>0 then block(p.x-s.camera,p.y-127,p.x-s.camera+65,p.y-101) end
    end
   end
  end
  for _,e in ipairs(s.enemies) do
   if not e.fieldBoss and e.hp<e.maxhp and C.canTargetEnemy(e) then
    local l,t=math.floor(e.x-s.camera-20),math.floor(C.enemyHeadY(e)-9)
    block(l,t,l+40,t+4)
   end
  end
  local places={}
  for _,o in ipairs(markOffsets) do
   local l,t=math.floor(x+o[1]-16+.5),math.floor(y+o[2]-16+.5)
   local free=l>=2 and t>=2 and l+34<=960 and t+34<=540
   for _,b in ipairs(obstacles) do
    if l<b[3]+2 and l+34>b[1] and t<b[4]+2 and t+34>b[2] then free=false;break end
   end
   if free then places[#places+1]={l,t} end
  end
  if #places==0 then return end
  local l,t=places[1][1],places[1][2]
  local phase=math.floor(c.t/12)%2
  f.endgameRun.protectionMark={places=places,phase=phase}
  local function ink(x0,y0,w,h,color)
   f.draws[#f.draws+1]={kind='rect',x=l+x0,y=t+y0,w=w,h=h,color=color,rerirMark=true}
  end
  -- A broken triangular band with three square lanterns, never a filled strike zone.
  local shadow='#4b3441';local brass='#deab53';local core=phase==0 and '#fff1ae' or '#fffde0'
  for _,seg in ipairs(markBridges) do
   ink(seg[1],seg[2],seg[3],seg[4],brass)
  end
  for _,p in ipairs(markLights) do
   ink(p[1]-5,p[2]-5,10,10,shadow)
   ink(p[1]-4,p[2]-3,8,6,brass)
   ink(p[1]-2,p[2]-2-phase,4,4+2*phase,core)
  end
 end


 local function pickups(rect,s,c,progress)
  if c.t<120 then return end
  for _,p in ipairs(progress.pickups) do
   if not p.owner and c.t<960 then
    rect(p.x-8,p.y-9,16,19,'#705845')
    rect(p.x-11,p.y-5,22,11,gold)
    rect(p.x-5,p.y-10,10,21,gold)
    rect(p.x-4,p.y-4,8,9,'#fffef0')
    rect(p.x-11,p.sole-3,22,2,pale,.77)
   elseif p.owner and c.t-p.t<12 then
    local a=s.actors[s.active];local u=(c.t-p.t)/12
    rect(p.x+(a.x-p.x)*u-3,p.y+(a.y-48-p.y)*u-3,7,7,pale,1-u)
   end
  end
  if progress.collected==3 and c.t<1020 then
   local a=s.actors[s.active]
   ring(rect,a.x,a.y-40,39,47,gold,.8)
  end
 end
 local function spike(rect,p)
  -- Rasterize the segment just travelled. The contact solver sweeps this same radius.
  local x0,y0=p.x-p.dx,p.y-p.dy
  local r=p.radius
  local xMin=math.ceil(math.min(x0,p.x)-r-.5)
  local xMax=math.floor(math.max(x0,p.x)+r-.5)
  local yMin=math.ceil(math.min(y0,p.y)-r-.5)
  local yMax=math.floor(math.max(y0,p.y)+r-.5)
  local previousL,previousR,firstY
  local function flush(y)
   if previousL then rect(previousL,firstY,previousR-previousL+1,y-firstY,'#e687a7') end
  end
  for y=yMin,yMax do
   local left,right
   for x=xMin,xMax do
    if G.distance2(x+.5,y+.5,x0,y0,p.x,p.y)<=r*r then
     left=left or x;right=x
    end
   end
   if left~=previousL or right~=previousR then
    flush(y);previousL,previousR,firstY=left,right,y
   end
  end
  flush(yMax+1)
  rect(math.floor(p.x)-2,math.floor(p.y)-1,4,2,'#fff0ce')
 end
 local function finalTrialOutline(rect,c,entry,progress)
  local impact=c.windows[entry.index].first
  if progress.collected==3 or c.t>impact then return false end
  local z=entry.shape
  local edge=c.t==impact and 5 or 3
  local color=c.t==impact and '#ff769f' or '#d8597b'
  rect(z.left,z.top,z.right-z.left,edge,color)
  rect(z.left,z.bottom-edge,z.right-z.left,edge,color)
  rect(z.left,z.top+edge,edge,z.bottom-z.top-2*edge,color)
  rect(z.right-edge,z.top+edge,edge,z.bottom-z.top-2*edge,color)
  return true
 end
 local function shots(rect,rays,shots,floor)
  for _,ray in ipairs(rays) do
   local ttl=ray.dy>0 and math.min(ray.life,(floor-ray.y)/ray.dy) or ray.life
   for t=1,ttl,5 do
    rect(ray.x+t*ray.dx,ray.y+t*ray.dy,5,2,pink,.6)
   end
  end
  for _,p in ipairs(shots) do
   if p.kind=='spike' then
    spike(rect,p)
   else
    rect(p.x-10,p.y-10,20,20,crimson)
    rect(p.x-7,p.y-12,14,24,crimson)
    rect(p.x-8,p.y-7,16,14,'#261826')
    rect(p.x-3,p.y-6,5,5,pink,.8)
   end
  end
 end
 return function(f,s,run,spec,mode,profile)
  local b,c,v=run.boss,run.cast,f.endgameRun
  local progress=c and c.path and M.trialProgress(c,s)
  local clear=run.status=='clear'
  v.stage,v.stageName=run.stage,run.stage==1 and '第一幕　狩人の爪' or '第二幕　深淵の長槍'
  v.phase=clear and 'clear' or run.phase
  v.card,v.variant,v.tick=c and c.key,c and c.variant,c and c.t or run.age
  v.hint=clear and '狩場の試練を終えた' or hint(run,c,progress)
  if run.phase=='fog-entry' or run.phase=='fog' then
   v.ward=run.fog.ward
   v.fogAttempt=run.fog.attempt
   v.lampVisible=run.phase=='fog' and c~=nil and not c.lamp
   v.lampReady=v.lampVisible and c.t>=84 and c.t<132
   v.lampOwner=c and c.lamp and c.lamp.owner
  elseif c and c.path then
   v.trial,v.collected=c.path,progress.collected
   v.protected=progress.protected
   if progress.burstDamage then
    local actor=s.actors[s.active]
    v.trialResult={protected=progress.protected,damage=progress.burstDamage[actor.id] or 0}
    if c.t<1020 then
     v.hint=progress.protected and '光が三つそろい、衝撃を防いだ' or string.format('全域衝撃　%dダメージ',v.trialResult.damage)
    end
   end
   if run.status=='fighting' then
    v.pickups={}
    for i,p in ipairs(progress.pickups) do v.pickups[i]={x=p.x,y=p.y,owner=p.owner} end
   end
  end
  f.boss={name=spec.name,hp=b.hp,maxhp=b.maxhp,x=b.x,y=b.y,dir=b.dir,phase=v.phase,label=c and c.title or v.stageName}
  if run.status=='failed' then return end

  local back={draws={}}
  if mode=='rect' and s.packRectArt then
   back.rectIndex,back.rectBatches={},f.rectBatches or {}
   f.rectBatches=back.rectBatches
  end
  local rect=paint(back,s.camera)
  if v.ward then
   local density=run.phase=='fog-entry' and math.min(1,run.age/36) or c.lamp and .35 or 1
   for i=1,5 do
    local u=((run.shared and run.shared.elapsed or s.t)*12+i*194)%1110
    rect(u-175,332+i*24,344,23,'#72576d',density*.24,true)
   end
  elseif c and c.path and c.t>=90 and c.t<1050 then
   local airY=spec.arena.floor-3.5*spec.arena.unit-47
   ring(rect,b.x,airY,102,65,crimson,c.t>=960 and .9 or .5)
   ring(rect,b.x,airY,79,49,crimson,.65)
   if c.path==2 and (c.burst.complete or progress.collected==3) then
    for _,sign in ipairs({-1,1}) do
     pixelsLine(rect,b.x+sign*75,airY-27,b.x+sign*53,airY+14,gold,4)
    end
   end
  elseif c and c.key=='RR12' then
   for i=1,6 do rect(b.x+i*14-52,24,4,405,gold,math.max(0,.23-c.t/456),true) end
  end
  local side=b.dir>0 and 'right' or 'left'
  local opacity=(run.phase=='fog-entry' or c and c.key=='RR05' and c.t<84) and .23 or nil
  local wind,hit,settle,index=C.stygianBeat(c and c.t,c and c.data.active_windows,c and c.data.recovery[1])
  local stalking=run.phase=='fog' or run.phase=='fog-entry'
  local cloak=math.sin(run.age*(stalking and 9 or 6)/60)
  local lunge=run.stage==1 and 24 or 18
  local lean=b.dir*(-15*wind+lunge*hit+12*settle+5*(index%2)*hit)
  local dip=wind*(stalking and 23 or 13)+11*hit+20*settle+(clear and 13 or 0)
  local kind=keyPose(c,clear)
  if kind~='idle' then
   -- The drawn key pose carries the lean and the crouch; only the cloak keeps moving.
   lean,dip=0,0
  end
  local function huntPose(u,v)
   local upper=(1-v)^1.25
   local side=(u-.5)*2
   local hem=math.max(0,-side*b.dir)*math.sin(math.pi*v)
   return lean*upper+b.dir*hem*(cloak*5-18*hit-12*settle),
          dip*math.min(1,(1-v)/.66)-hem*(cloak*3+8*hit)
  end
  local art=C.stygianRerirArt[kind][side]
  local height=art.profiles.legacy.height
  v.pose=kind
  if run.age==0 and not c and not clear then
   C.drawFieldDisplayArt(back,art,b.x-s.camera,b.y,height,mode,profile,false,nil,nil,opacity)
  else
   C.drawBossPose(back,art,b.x-s.camera,b.y,height,mode,profile,huntPose,opacity,3)
  end
  -- The line claws and spear stand in for the idle drawing only; key poses draw their own.
  if not clear and kind=='idle' then actionPose(rect,b,c,run.stage) end
  table.move(f.draws,1,#f.draws,#back.draws+1,back.draws)
  f.draws=back.draws
  if c then
   rect=paint(f,s.camera)
   fogDraw(rect,b,c,v,spec.arena.floor)
   local hints=M.cues(run,c)
   v.areas={};v.shots=#c.shots
   if hints.road then
    rect(math.min(hints.road.from,hints.road.to),472,math.abs(hints.road.from-hints.road.to),3,pink,.8)
    if c.key=='RR02' and not s.reducedMotion then
     for i=1,2 do
      local gx=hints.road.from+(hints.road.to-hints.road.from)*(i*.32)
      rect(gx-16,spec.arena.floor-118,32,102,crimson,i==1 and .22 or .12,true)
     end
    end
   end
   if (c.key=='RR07' or c.key=='RR10') and c.data.active_windows then
    for _,w in ipairs(c.data.active_windows) do
     if c.t>=w[2] and c.t<w[2]+12 then
      local fade=1-(c.t-w[2])/12
      rect(b.x+b.dir*42-28,spec.arena.floor-64,56,10,pink,.55*fade)
     end
    end
   end
   for _,entry in ipairs(hints.areas) do
    local z=entry.shape
    local visible=true
    if entry.final then
     visible=finalTrialOutline(rect,c,entry,progress)
    else
     local draw=rect
     if c.key=='RR01' or c.key=='RR02' or (not entry.active and (c.key=='RR06' or c.key=='RR10')) then
      -- The packed foreground paints translucent fills solid. Keep the four edges visible.
      draw=function(x,y,w,h,color,opacity,fill)
       if not fill then rect(x,y,w,h,color,opacity) end
      end
     end
     G.drawShape(draw,z,entry.active and pink or crimson,entry.active,true)
    end
    if visible then
     v.areas[#v.areas+1]={left=z.left,right=z.right,top=z.top,bottom=z.bottom,index=entry.index,active=entry.active,final=entry.final}
    end
   end
   meleeMark(rect,c,hints.areas)
   if progress and run.status=='fighting' then pickups(rect,s,c,progress) end
   shots(rect,hints.rays,c.shots,spec.arena.floor)
   if progress and progress.collected==3 and c.t>=120 and c.t<1020 and run.status=='fighting' and s.actors[s.active].hp>0 then
    protectionMark(f,s,s.actors[s.active],c)
   end
  end
  f.commands=#f.draws
 end
end
