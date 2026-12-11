return function(C,G,M)
 local ink,crimson,pink,white,gold,safe='#432036','#d44862','#ff91a8','#fff3dd','#ffd4ad','#cef2cc'
 local stageNames={'死の気配','命の裁定','冥界の門','最後の審問'}
 local function painter(f,camera)
  return function(x,y,w,h,color,alpha,soft,angle)
   if w>0 and h>0 then
    f.draws[#f.draws+1]={kind='rect',x=x-camera,y=y,w=w,h=h,color=color,opacity=alpha,translucentFill=soft,rotation=angle}
   end
  end
 end
 local function line(rect,x0,y0,x1,y1,color,width,alpha)
  local dx,dy=x1-x0,y1-y0
  rect(x0,y0,math.sqrt(dx*dx+dy*dy),width,color,alpha,false,math.atan(dy,dx))
 end
 local function outline(rect,x,y,w,h,color,alpha)
  for i=0,47 do
   local theta=math.pi*i/24
   rect(x+math.cos(theta)*w,y+math.sin(theta)*h,5,3,color,alpha)
  end
 end
 local function eye(rect,x,y,wide,open,alpha)
  rect(x-wide*.53,y-2,wide*1.06,4,ink,alpha,true)
  local h=math.max(3,open*wide*.34)
  outline(rect,x,y,wide,h,crimson,alpha*.82)
  if open>.14 then
   outline(rect,x,y,h*.48,h*1.26,pink,alpha)
   rect(x-2,y-h*.84,5,h*1.68,white,alpha*.65,true)
  end
 end
 local function shadow(rect,p,outlineColor)
  outline(rect,p.x,p.y,11,16,outlineColor,.92)
  rect(p.x-3,p.y-10,6,7,white)
  rect(p.x-5,p.y-2,10,9,gold)
  rect(p.x-3,p.y+8,6,4,white)
  rect(p.x-10,p.sole-3,20,2,outlineColor,.78)
 end
 local function gate(rect,x,w,y,openInterior)
  rect(x-w,y-107,4,108,safe,.92)
  rect(x+w-3,y-107,4,108,safe,.92)
  rect(x-w,y-109,w*2,4,safe,.92)
  rect(x-w,y-3,w*2,4,safe,.84)
  if not openInterior then rect(x-w+3,y-104,w*2-6,101,safe,.13,true) end
  for i=0,5 do
   local dx=i*36+9
   local y0=y-9-i%2*7
   rect(x-w-dx,y0,9,3,crimson,.86)
   rect(x+w+dx-9,y0,9,3,crimson,.86)
  end
 end
 local function verdictHint(result)
  if result=='gate' then return '終告 4　門の中で裁定を免れた' end
  if result=='avoided' then return '終告 4　裁定を回避した' end
  if result=='down' then return '終告 4　裁定で仲間が倒れた' end
  return '終告 4　この裁定は終了した'
 end
 local function hint(r,c,p)
  if r.status=='clear' then return '最後の審問を終えた' end
  if r.status=='failed' or r.status=='spectate' then return '復活の灯を使い切った。観戦中' end
  if r.wipe then
   return r.wipe.wait>0 and string.format('復帰まで %.1f秒',r.wipe.wait/60) or '安全な足場を待っています'
  end
  if r.aid then return string.format('救助中 %.1f秒。相方のそばで止まる',(r.aid.finish-r.age)/60) end
  if r.protected>0 then return '復帰の保護中。攻撃や技で保護が終わる' end
  if r.phase=='enter' or r.phase=='phase' then return stageNames[r.stage] end
  if not c then return '間合いを取る' end
  if c.t>=c.recover then return string.format('反撃の隙 %.1f秒',(c.stop-c.t)/60) end
  if p.waived then return '復帰前の裁定から外れた' end
  if c.key=='RN05' then return c.t<c.data.lock_ticks[1] and '確定死の指名。線が固定されるまで見る' or '確定死の線が固定された。横へ離れる' end
  if c.key=='RN06' then
   return c.t<660 and '命の返還。影を二つ拾う' or '返還の受付終了。まもなく裁定'
  end
  if c.key=='RN07' then return '左右の帳の間にある門へ移動する' end
  if c.key=='RN08' then
   if c.t<840 and p.downGeneration~=r.generation then return '今回の裁定は対象外' end
   if c.t<240 then return '終告 1　羽の射線から離れる' end
   if c.t<612 then return '終告 2　門を開くために影を二つ拾う' end
   if c.t>=840 then return verdictHint(p.finalVerdict) end
   return p.gateX and '終告 3　開いた門の中へ。外側に確定死の裁定' or '終告 3　門が開かなかった。裁定に備える'
  end
  if c.key=='RN12' then return p.arrived and '冥路の終端に到達した' or '冥路の通過印を左から順にたどり、右の門へ' end
  if c.key=='RN02' then return '床の波はジャンプで避け、落ちた命は影から回収する' end
  if c.key=='RN03' then return '離れた命を、床と上段の影に触れて取り戻す' end
  return c.data.title
 end
 local function verdictEye(rect,g,tick,lock,active)
  -- Center the eye in the live personal lane, even where the arena clips it.
  local x=math.floor((g.left+g.right)/2)
  local y=math.floor(g.top)+18
  local half=math.min(13,math.floor((g.right-g.left)/2)-3)
  if half<5 then return end
  local open=active and 7 or tick>=lock and 5 or 2+math.floor(2*tick/lock)
  local rim='#702b46';local lid='#f093a4'
  rect(x-half,y-1,2*half,3,rim)
  rect(x-half+3,y-open+1,2*half-6,2*open-1,rim)
  rect(x-half+6,y-open,2*half-12,2,lid)
  rect(x-half+6,y+open-1,2*half-12,2,lid)
  rect(x-2,y-open+1,4,2*open-2,active and '#fff6d9' or '#ffdae0')
  if tick>=lock then
   rect(x-1,y+open+2,2,active and 16 or 4,'#ffb6b8')
   if active then rect(x-4,y+open+12,8,2,'#fff6d9') end
  end
 end
 local function drawBolt(rect,segment)
  local x0,y0,x1,y1,r=table.unpack(segment)
  local left,right=math.ceil(math.min(x0,x1)-r-.5),math.floor(math.max(x0,x1)+r-.5)
  local top,bottom=math.ceil(math.min(y0,y1)-r-.5),math.floor(math.max(y0,y1)+r-.5)
  -- Equal adjacent scanlines share a rectangle. Use world pixel centres on the swept capsule.
  local prevLeft,prevRight,first,shade
  for y=top,bottom+1 do
   local lo,hi=left,right
   if y>bottom then hi=lo-1 else
    while lo<=hi and G.distance2(lo+.5,y+.5,x0,y0,x1,y1)>r*r do lo=lo+1 end
    while hi>=lo and G.distance2(hi+.5,y+.5,x0,y0,x1,y1)>r*r do hi=hi-1 end
   end
   local color=y+.5<(y0+y1)/2 and '#ff91a8' or '#b94363'
   if lo~=prevLeft or hi~=prevRight or color~=shade then
    if first and prevLeft<=prevRight then rect(prevLeft,first,prevRight-prevLeft+1,y-first,shade) end
    prevLeft,prevRight,first,shade=lo,hi,y,color
   end
  end
 end
 local function battleCues(rect,r,c,v)
  local b=r.boss
  local floor=r.spec.arena.floor
  if c.key=='RN02' and c.t<66 then
   local endX=G.clamp(r.spec,b.x+c.dir*530)
   rect(math.min(b.x,endX),floor-9,math.abs(endX-b.x),4,crimson)
  end
  if c.key=='RN01' or c.key=='RN08' or c.key=='RN10' then
   local stops=c.key=='RN01' and {60,78,96} or c.key=='RN08' and {120,120,120} or {54}
   for i,stop in ipairs(stops) do
    if c.t<stop then
     local slope=c.key=='RN10' and 0 or (i-2)*15
     local x0,y0=c.startX+c.dir*30,c.startY-(c.key=='RN10' and 0 or 24)
     for dx=8,260,18 do
      local drawX=x0+c.dir*dx
      if drawX>4 and drawX<956 then rect(drawX,y0+math.tan(math.rad(slope))*dx,7,3,pink,.77) end
     end
    end
   end
   if c.key=='RN10' and c.t>=114 and c.t<150 then
    local edge=G.clamp(r.spec,c.startX+c.dir*4*r.spec.arena.unit,5)
    for x=math.min(edge,c.startX),math.max(edge,c.startX),14 do rect(x,c.startY,5,4,pink,.8) end
    line(rect,edge,c.startY,edge-c.dir*26,c.startY-9,gold,4,.9)
   end
  end
  -- RN02's wave: paint the box the hit test used on this tick (the sweep from the old
  -- to the new position, .4U tall), including the tick on which it reaches a wall.
  for _,g in ipairs(c.waveFrame or {}) do
   local w=g.right-g.left
   rect(g.left,g.top,w,g.bottom-g.top,ink,.88)
   rect(g.left,g.top,w,4,pink,.97)
   rect(g.left,g.bottom-4,w,4,crimson)
  end
  for _,segment in ipairs(c.boltFrame or {}) do drawBolt(rect,segment) end
  v.areas={}
  for _,z in ipairs(M.hazards(r,c)) do
   local g=z.shape
   local paint=rect
   if c.key=='RN07' then
    -- The curtain tests horizontal position at every height. Extend each wing
    -- to the screen edge and ceiling without painting below the solid floor.
    if g.left==r.spec.arena.left then g.left=0 else g.right=960 end
    local lowerTop=g.top
    g.top=0
    paint=function(x,y,w,h,color,opacity,soft)
     w=math.min(w,g.right-x)
     if soft and y<lowerTop then
      rect(x,y,w,lowerTop-y,color,z.active and .10 or .05,true)
      rect(x,lowerTop,w,y+h-lowerTop,color,opacity,true)
     else rect(x,y,w,h,color,opacity,soft) end
    end
   end
   G.drawShape(paint,g,z.active and pink or z.judge and white or crimson,z.active,c.t>=(c.data.lock_ticks[1] or 0))
   if z.judge and c.t>=c.data.lock_ticks[1] then
    for y=g.top,g.bottom-10,20 do line(rect,g.left,y,g.right,y+10,pink,2,.77) end
   end
   if z.judge then verdictEye(rect,g,c.t,c.data.lock_ticks[1],z.active) end
   v.areas[#v.areas+1]={left=g.left,right=g.right,top=g.top,bottom=g.bottom,active=z.active,judge=z.judge}
  end
  if c.key=='RN07' and c.t<252 then
   local x,w=M.curtain(r,c)
   v.safe={x=x,width=w}
   gate(rect,x,w,floor)
   if c.t<72 then rect(c.endMark-4,floor-13,8,12,safe,.84) end
  end
 end
 local function verdictFloor(rect,spec,gateX,tick)
  local arena=spec.arena
  local function mark(left,right)
   if right<=left then return end
   rect(left,arena.floor-4,right-left,4,'#d44862',.90)
   if tick==840 then rect(left,arena.floor-8,right-left,4,'#ff91a8') end
  end
  local first,last=math.ceil(arena.left-.5),math.floor(arena.right-.5)+1
  if gateX then
   local radius=.7*arena.unit
   mark(first,math.ceil(gateX-radius-.5))
   mark(math.floor(gateX+radius-.5)+1,last)
  else mark(first,last) end
 end
 local function objectives(rect,s,r,c,p,v)
  if p.waived then return end
  local floor=r.spec.arena.floor
  -- RN06's verdict (first tick of its window) and RN12's timeout damage test only the
  -- owner's state, not a position: tint the whole field on exactly those ticks.
  if c.key=='RN06' and not p.done or c.key=='RN12' and not p.arrived then
   local w=c.data.active_windows[1]
   local last=c.key=='RN06' and w[1] or w[2]-1
   if c.key=='RN06' and c.t>=660 and c.t<w[1] then verdictFloor(rect,r.spec,nil,c.t) end
   if c.t>=w[1] and c.t<=last then
    rect(0,0,960,floor,pink,.12,true)
    rect(0,floor-8,960,4,pink)
   end
  end
  local starts={RN03=78,RN06=60,RN08=252}
  local ends={RN03=606,RN06=660,RN08=612}
  local start=starts[c.key]
  if start then
   local stop=ends[c.key]
   if c.key~='RN08' or c.t>=240 then
    v.shadows={}
    v.found,v.goal=p.found,c.key=='RN03' and #p.shadows or 2
   end
   if c.t>=start and c.t<stop then
    for _,item in ipairs(p.shadows) do
     if not item.taken then
      v.shadows[#v.shadows+1]={x=item.x,y=item.y,id=item.id}
      shadow(rect,item,c.key=='RN06' and gold or pink)
     end
    end
    if #v.shadows>0 then v.untilTick=stop-c.t end
   elseif c.t<start and (c.key~='RN08' or c.t>=240) then
    for _,p in ipairs(r.spec.arena.shadowSlots) do rect(p[1]-11,p[2]-5,22,3,gold,.68) end
   end
  end
  if c.key=='RN08' then
   v.beat=c.t<240 and 1 or c.t<612 and 2 or c.t<840 and 3 or 4
   for i=1,4 do rect(435+i*17,49,11,6,i==v.beat and white or ink,.9) end
   local exempt=p.downGeneration~=r.generation and (c.t<840 or p.finalVerdict=='prior-down')
   if not exempt and p.gateX and c.t<=846 then
    local w=.7*r.spec.arena.unit
    v.gate={x=p.gateX,width=w,inside=M.gate(s,r,c)}
    gate(rect,p.gateX,w,floor,true)
   end
   if not exempt and c.t>=612 and c.t<=840 then verdictFloor(rect,r.spec,p.gateX,c.t) end
  elseif c.key=='RN12' and c.t>=30 and c.t<c.recover then
   v.road={passed=p.passed,total=#r.spec.arena.road}
   local current=r.spec.arena.road[p.passed+1]
   if current then v.road.x,v.road.y=current[1],current[2]-24 end
   for i,point in ipairs(r.spec.arena.road) do
    local color=i==p.passed+1 and safe or '#657b79'
    if i<=p.passed then color='#a3b8af' end
    outline(rect,point[1],point[2]-20,17,i==#r.spec.arena.road and 41 or 19,color,.87)
    rect(point[1]-16,point[2]-3,32,3,color)
   end
  end
 end
-- Key pose for each card stage (docs/stygian-motion-v1/RONOVA.md P-keys; order-37 sheet).
 -- Early recoveries (RN03/RN06/RN12) move c.recover, so the closing hand is timed from it.
 local function shotAt(c,t,length)
  for _,w in ipairs(c.data.active_windows) do
   if t>=w[1] and t<w[1]+length then return true end
  end
 end
 local function keyPose(r,c)
  if not c or r.status=='clear' then return 'idle' end
  local t,k,back=c.t,c.key,c.recover
  if k=='RN01' then
   if t<48 then return 'close' end
   if t<162 then return shotAt(c,t,12) and 'palm-down' or 'sweep' end
  elseif k=='RN02' then
   return t<24 and 'palm-down' or t<66 and 'sweep' or t<162 and 'floor-cut' or 'idle'
  elseif k=='RN03' then
   if t<66 then return 'close' end
   if t<78 then return 'open' end
   if t>=back-6 and t<back then return 'close' end
  elseif k=='RN04' then
   return t>=66 and t<96 and 'sweep' or t>=96 and t<114 and 'palm-down' or 'idle'
  elseif k=='RN05' then
   return t>=36 and t<132 and 'point' or t>=132 and t<144 and 'close' or 'idle'
  elseif k=='RN06' then
   if t<back then return t<math.min(708,back-24) and 'open' or 'close' end
  elseif k=='RN07' then
   return t<72 and 'open' or t<252 and 'close' or t<270 and 'open' or 'idle'
  elseif k=='RN08' then
   if t<60 then return 'idle' end
   if t<120 then return 'sweep' end
   if t<240 then return 'palm-down' end
   if t<840 then return 'open' end
   return t<1104 and 'close' or 'idle'
  elseif k=='RN09' then
   return t<168 and 'close' or 'idle'
  elseif k=='RN10' then
   return t<54 and 'point' or t<114 and 'sweep' or t<150 and 'palm-down' or t<216 and 'close' or 'idle'
  elseif k=='RN11' then
   if t<72 then return 'palm-down' end
   if t<120 then return shotAt(c,t,12) and 'floor-cut' or 'palm-down' end
  elseif k=='RN12' then
   if t<back-30 then return 'open' end
   if t<back then return 'close' end
   return t<back+168 and 'float' or 'idle'
  end
  return 'idle'
 end
 -- Face (wing root) offset of each pose from the retained idle, display px for the right facing
 -- (evidence/ronova-stygian-pose-audit.json wingShift).
 local wingShift={idle={0,0},['palm-down']={-1,-1},sweep={-1,-1},['floor-cut']={-1,-1},point={-2,-1},
  open={-2,-1},close={-1,-1},float={2,-15}}
 return function(f,s,r,spec,mode,profile)
  local v,b,c=f.endgameRun,r.boss,r.cast
  local p=c and M.progress(s,c)
  local a,other=s.actors[s.active],s.actors[3-s.active]
  v.stage,v.stageName=r.stage,stageNames[r.stage]
  v.phase=r.status=='clear' and 'clear' or r.wipe and 'returning' or c and c.t>=c.recover and 'recover' or r.phase
  v.life,v.maxLife,v.lamps,v.maxLamps=r.life,spec.life.max,r.lamps,spec.revive.lamps
  v.returnTicks=r.wipe and r.wipe.wait or nil
  v.protection=r.protected
  v.aidVisible=r.status=='fighting' and not r.wipe and a.hp>0 and other.hp<=0 and r.aidCooldown==0
  v.aidReady=v.aidVisible and math.abs(a.x-other.x)<=spec.revive.aidRange and math.abs(a.y-other.y)<=48 and not r.aid
  v.aidTicks=r.aid and r.aid.finish-r.age or nil
  v.aidCooldown=r.aidCooldown
  v.card,v.tick,v.hint=c and c.key,c and c.t or r.age-r.phaseAt,hint(r,c,p)
  if c and c.key=='RN08' then v.finalVerdict=p.finalVerdict end
  if c and c.t>=c.recover and (c.key=='RN08' or c.key=='RN12') then v.pose='RN09' end
  if r.lastDown and r.age-r.lastDown.at<=12 then v.lastDown=r.lastDown end
  f.boss={name=spec.name,hp=b.hp,maxhp=b.maxhp,x=b.x,y=b.y,dir=b.dir,phase=v.phase,
   label=c and c.data.title or v.stageName}
  local back={draws={}}
  if mode=='rect' and s.packRectArt then
   back.rectIndex,back.rectBatches={},f.rectBatches or {}
   f.rectBatches=back.rectBatches
  end
  local rect=painter(back,s.camera)
  local inFinale=c and c.key=='RN08'
  local wind,hit,settle=C.stygianBeat(c and c.t,c and c.data.active_windows,c and c.recover)
  local _,wingHit,wingSettle=C.stygianBeat(c and math.max(0,c.t-5),c and c.data.active_windows,c and c.recover)
  local ease=C.stygianEase
  local down=0
  if v.pose then
   local age=c.t-c.recover
   local span=math.max(65,c.stop-c.recover)
   local stand=math.min(50,span*.38)
   down=ease((age+1)/18)*(1-ease((age-span+stand)/stand))
  elseif r.status=='clear' then
   down=1
  end
  local rate=inFinale and .80 or .38+r.stage*.10
  local open=math.min(1,rate+.28*hit+.15*wind)*(1-.83*down)
  eye(rect,480,170,inFinale and 228 or 168,open,inFinale and .64 or .41)
  local hover=.20-.15*down+.06*wind
  local y=b.y-spec.arena.unit*hover+math.sin(r.age/15)*3*(1-down)
  local art=C.stygianRonovaArt
  local direction=b.dir<0 and 'left' or 'right'
  local kind=keyPose(r,c)
  v.bodyPose=kind
  local shift=wingShift[kind]
  local wingX,wingY=b.x-s.camera+b.dir*shift[1],y+shift[2]
  if r.age==0 and not c and down==0 then
   C.drawFieldDisplayArt(back,art.wings,wingX,wingY-98,112,mode,profile,false)
  else
   local fold=.66*down+.38*wingSettle
   local function wingPose(u,v)
    local side=(u-.5)*2
    local tip=math.abs(side)^1.3
    local beat=math.sin(r.age/12+v*1.9)
    return side*tip*(14*wind+25*wingHit-16*fold+4*beat),
           tip*(12*wind-13*wingHit+16*fold)+side*tip*(wingHit*5-beat*2)
   end
   C.drawBossPose(back,art.wings,wingX,wingY-98+16*down,112-16*down,
                  mode,profile,wingPose,1-.32*down,3)
  end
  local lean=b.dir*(-11*wind+9*hit+11*settle+9*down)
  local dip=8*wind+7*hit+8*settle+16*down
  if kind~='idle' then
   -- The drawn key pose carries the gesture; only the RN09 settle still sinks the body.
   lean,dip=b.dir*9*down,16*down
  end
  local body=art[kind][direction]
  C.drawBracedBoss(back,body,b.x-s.camera,y,body.profiles.legacy.height,mode,profile,lean,dip)
  table.move(f.draws,1,#f.draws,#back.draws+1,back.draws)
  f.draws=back.draws
  rect=painter(f,s.camera)
  if c and (r.shared or not r.wipe) then
   battleCues(rect,r,c,v)
   if r.status=='fighting' and not r.wipe then objectives(rect,s,r,c,p,v) end
  end
  for _,p in ipairs(r.echoes) do shadow(rect,p,gold) end
  if r.protected>0 then
   for _,owner in ipairs(s.actors) do
    if owner.hp>0 then outline(rect,owner.x,owner.y-42,29,48,white,.75) end
   end
  end
  if v.lastDown then
   local down=s.actors[v.lastDown.actor]
   for i=0,3 do rect(down.x-14+i*9,down.y-26-i%2*11,5,17,white,.56) end
  end
  if v.pose=='RN09' then
   local age=c.t-c.recover
   for i=1,3 do
    local fx=b.x+(i-2)*38+math.sin((age+i*14)/10)*10
    local fy=y-86+((age*1.4+i*19)%78)
    rect(fx-4,fy,8,4,white,.62)
   end
  end
  if c and c.key=='RN12' and c.t>=30 and c.t<c.recover then
   for i=1,6 do rect(80+i*130,36,3,spec.arena.floor-52,gold,.14,true) end
  end
  if c and (c.key=='RN07' or c.key=='RN10') and c.data.active_windows then
   for _,w in ipairs(c.data.active_windows) do
    if c.t>=w[2] and c.t<w[2]+12 then
     local fade=1-(c.t-w[2])/12
     rect(c.mark-32,spec.arena.floor-14,64,8,pink,.55*fade)
    end
   end
  end
  if r.wipe and r.wipe.wait and r.wipe.wait>0 then
   local q=1-r.wipe.wait/120
   outline(rect,spec.arena.playerX,spec.arena.floor-38,24+12*(1-q),38,gold,.72)
  end
  if v.aidVisible then rect(other.x-14,other.y-5,28,4,v.aidReady and safe or gold,.92) end
  f.commands=#f.draws
 end
end
