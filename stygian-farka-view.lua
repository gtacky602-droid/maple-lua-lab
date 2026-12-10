return function(C,G,M)
 local ink,amber,white,wind,fire='#3c435b','#885922','#fff7df','#78e7d4','#ff9c66'
 local labels={'双剣の手ほどき','風と炎の二刀','終盤の連係'}
 local hints={FK01='五連撃。背後か剣の届かない位置へ',FK02='跳び斬り。固定された着地点の前から離れる',
   FK03='二刀を突き立てる。着地点の印の外へ',FK04='交差する切り上げ。背後か間合いの外へ',
   FK06='二刀を構え直している'}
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
 local function oval(rect,x,y,rx,ry,color,alpha)
  for i=0,23 do
   local a=math.pi*i/12
   rect(x+math.cos(a)*rx,y+math.sin(a)*ry,6,3,color,alpha)
  end
 end
 local function attackWindow(c)
  if not c then return end
  for i,w in ipairs(c.card.active_windows) do
   if c.t>=w[1] and c.t<w[2] then return i end
  end
 end
 local function stance(c,i)
  if not c then return 0,0,1 end
  local k,t=c.key,c.t
  if t>=c.card.recovery[1] then return -.62,-.65,.98 end
  if k=='FK03' then
   if t<66 then return -.25,.16,.94 end
   return -1.48,-1.56,t<102 and 1 or .92
  elseif k=='FK04' then
   if t<54 then return .68,.41,.96 end
   return i==1 and 1.16 or .94,i==2 and 1.32 or -.62,1
  elseif k=='FK05' then
   if t<105 then return -.48,-.60,.93 end
   if t<120 then return -.04,-.26,.98 end
   if t<171 then return .64,1.00,1 end
   return 1.03,.83,1
  elseif k=='FK02' then return t<90 and .37 or -.28,.81,t<66 and .94 or 1
  elseif k=='FK06' then return -.65,.34,1
  else
   local angles={-.05,.12,.98,-.42,.10}
   return angles[i or 4],angles[i and math.max(1,i-1) or 2],1
  end
 end
 local function blades(f,s,r,c,mode,profile)
  local b=r.boss
  local art=C.stygianFarkaArt
  local side=b.dir>0 and 'right' or 'left'
  local body,pose=art[side],art.hands[side]
  local i=attackWindow(c)
  local front,back,size=stance(c,i)
  local h=152*size
  local windup,hit,settle=C.stygianBeat(c and c.t,c and c.card.active_windows,c and c.card.recovery[1])
  local step=C.stygianEase
  local phase=r.phase=='phase' and math.sin(math.pi*step((r.age-r.phaseAt)/r.spec.timing.shift)) or 0
  local brace=c and c.key=='FK06' and math.sin(math.pi*step(c.t/c.card.total_ticks)) or 0
  local plant=c and c.key=='FK03' and step((c.t-92)/12)*(1-step((c.t-115)/29)) or 0
  local bow=r.status=='clear' and step((r.endAge or 0)/42) or 0
  local lean=b.dir*(-9*windup+15*hit+8*settle-8*brace+8*plant+8*bow)
  local dip=7*windup+9*settle+17*brace+17*plant+14*phase+16*bow+math.sin(r.age/12)*1.4
  local powered=r.stage>1 or c and (c.key=='FK02' and c.t>=96 or c.key=='FK06' and r.infused)
  local frontDirection,backDirection=b.dir,b.dir
  if not c or c.t>=c.card.recovery[1] or c.key=='FK06' then
   frontDirection=-b.dir
   if not c then front,back=-.63,-.60 end
  end
  front,back=front+.58*brace-.38*phase,back-.35*brace+.42*phase
  local rect=painter(f,s.camera)
  local function drawSword(hand,dir,angle,color,w)
   local x,y=b.x+pose[hand][1]*size,b.y+pose[hand][2]*size
   local dx,dy=C.stygianGrip(lean,dip,h,b.y-y)
   x,y=x+dx,y+dy
   C.drawSocketArt(f,art.sword,x-s.camera,y,w,dir,angle,mode,profile)
   if powered or i then
    local dx,dy=dir*math.cos(angle),-math.sin(angle)
    line(rect,x+dx*22,y+dy*22,x+dx*(w*.81),y+dy*(w*.81),powered and color or white,i and 4 or 2,.92)
   end
  end
  if c and c.key=='FK05' and c.t>=84 and c.t<105 then
   local start=#f.draws+1
   C.drawFieldDisplayArt(f,body,b.x-b.dir*22-s.camera,b.y,145,mode,profile,false,nil,nil,.26)
   for j=start,#f.draws do f.draws[j].motionOnly=true end
  end
  drawSword('back',backDirection,back,wind,90)
  C.drawBracedBoss(f,body,b.x-s.camera,b.y,h,mode,profile,lean,dip)
  drawSword('front',frontDirection,front,fire,94)
 end
 local function prompt(s,r,parent,c)
  if r.status=='clear' then return '鍛錬を終えた' end
  if r.phase=='enter' then return '剣が動く前に、間合いを見ておけ' end
  if r.phase=='phase' then return labels[r.stage] end
  if not c then return '次の構えを見る' end
  if parent.t>=parent.card.recovery[1] then
   return string.format('反撃の隙 %.1f秒',(parent.card.total_ticks-parent.t)/60)
  end
  if c.t>=c.card.recovery[1] then
   return string.format('連係の途中。反撃の隙 %.1f秒',(r.spec.timing.chainAt-parent.t)/60)
  end
  if c.key=='FK05' then
   if c.t<111 then return '一撃目は低い。跳んでかわす' end
   local a=s.actors[s.active]
   if a.ground and a.y<r.spec.arena.floor then return '二撃目は高い。下＋Spaceで床へ降りる' end
   return '二撃目は高い。地面に着地する'
  end
  return hints[c.key]
 end
 local function slashOutline(rect,g)
  local x,y,w,h=g.left,g.top,g.right-g.left,g.bottom-g.top
  if w<=0 or h<=0 then return end
  rect(x,y,w,2,amber,.92)
  rect(x,y,2,h,amber,.92)
  rect(g.right-2,y,2,h,amber,.92)
  rect(x,g.bottom-3,w,3,amber,.95)
  for mark=x+5,g.right-6,18 do rect(mark,g.bottom-8,5,3,white,.95) end
 end
 -- Trace the two-pixel rim of the same diagonal capsule used by G.bodyContact.
 local function crossRows(c,g,index)
  c.crossRims=c.crossRims or {}
  local old=c.crossRims[index]
  if old and old.x==g.x and old.y==g.y and old.dir==g.direction then return old.rows end
  local x0,x1=g.x+g.direction*g.u0*g.unit,g.x+g.direction*g.u1*g.unit
  local y0,y1=g.y-g.v0*g.unit,g.y-g.v1*g.unit
  local radius=g.radius*g.unit
  local left,right=math.ceil(g.left-.5),math.floor(g.right-.5)
  local rows={}
  for y=math.ceil(g.top-.5),math.floor(g.bottom-.5) do
   local py=y+.5
   local q=math.max(0,math.min(1,(py-y0)/(y1-y0)))
   local seed=math.max(left,math.min(right,math.floor(x0+(x1-x0)*q)))
   local function span(r)
    local function inside(x) return G.distance2(x+.5,py,x0,y0,x1,y1)<=r*r end
    if right<left or not inside(seed) then return end
    local a,b=left,seed
    while a<b do local m=math.floor((a+b)/2);if inside(m) then b=m else a=m+1 end end
    local lo=a
    a,b=seed,right
    while a<b do local m=math.ceil((a+b)/2);if inside(m) then a=m else b=m-1 end end
    return lo,a+1
   end
   local lo,hi=span(radius)
   if lo then
    local mid,far=span(radius-2)
    if not mid then rows[#rows+1]={lo,y,hi-lo,1}
    else
     if mid>lo then rows[#rows+1]={lo,y,mid-lo,1} end
     if hi>far then rows[#rows+1]={far,y,hi-far,1} end
    end
   end
  end
  c.crossRims[index]={x=g.x,y=g.y,dir=g.direction,rows=rows}
  return rows
 end
 local function crossCue(rect,r,c,v)
  local windows=c.card.active_windows
  if c.t>=windows[#windows][2] then return end
  local a,b=M.geometry(r,c,1),M.geometry(r,c,2)
  v.crossPreview={left=math.min(a.left,b.left),right=math.max(a.right,b.right),
   top=math.min(a.top,b.top),bottom=math.max(a.bottom,b.bottom),dir=c.dir,serial=c.serial,
   chain=c.chain==true or c.offset>0}
  local first=c.t>=windows[1][1] and c.t<windows[1][2] and 2 or 1
  for _,i in ipairs({first,3-first}) do
   local g=i==1 and a or b
   if c.t<windows[i][2] then
    local color=c.t<windows[i][1] and '#d2a65a' or i==1 and '#ffad73' or '#80e8d7'
    for _,p in ipairs(crossRows(c,g,i)) do rect(p[1],p[2],p[3],p[4],color) end
   end
  end
 end
 local function cues(rect,r,c,v)
  v.areas={}
  for _,z in ipairs(M.cues(r,c)) do
   local g=z.area
   local color=z.high and ink or amber
   if c.key~='FK04' then
    if z.preview then slashOutline(rect,g) else G.drawShape(rect,g,color,false,c.t>=c.lock) end
    if z.active then
     if g.kind=='rect' then
      rect(g.left+3,g.top+3,g.right-g.left-6,g.bottom-g.top-6,z.high and wind or fire,.31,true)
      rect(g.left+3,g.bottom-6,g.right-g.left-6,3,white,.94)
     else
      local x0,x1=g.x+g.direction*g.u0*g.unit,g.x+g.direction*g.u1*g.unit
      local y0,y1=g.y-g.v0*g.unit,g.y-g.v1*g.unit
      line(rect,x0,y0,x1,y1,z.index==1 and fire or wind,7,.95)
     end
    end
   end
   v.areas[#v.areas+1]={left=g.left,right=g.right,top=g.top,bottom=g.bottom,active=z.active,index=z.index}
  end
  if c.destination and c.t<c.card.active_windows[1][2] then
   v.destination,v.floor=c.destination,c.floor
   if c.key=='FK03' then
    local width=1.15*r.spec.arena.unit
    oval(rect,c.destination,c.floor-11,width,10,amber,.9)
    if c.t>=30 then
     local shrink=math.max(0,1-(c.t-30)/72)
     oval(rect,c.destination,c.floor-17,width*(.55+.45*shrink),8,white,.85)
    end
    rect(c.destination-8,c.floor-14,16,3,white,.94)
    if c.t>=102 then
     for i=1,2 do oval(rect,c.destination,c.floor-18,width-10*i,9,i==1 and wind or fire,.94) end
    end
   else
    local x0,x1=math.min(c.x,c.destination),math.max(c.x,c.destination)
    rect(x0,c.floor-10,x1-x0,4,amber,.86)
    rect(c.destination-10,c.floor-7,20,3,white,.87)
    if c.key=='FK05' and c.t>=54 and c.t<108 then
     for i=1,2 do
      local gx=c.x+(c.destination-c.x)*(i*.35)
      rect(gx-16,c.floor-112,32,96,wind,i==1 and .22 or .12,true)
     end
    end
   end
  elseif c.key=='FK03' and c.destination and c.t>=c.card.active_windows[1][2] and c.t<c.card.active_windows[1][2]+12 then
   local fade=1-(c.t-c.card.active_windows[1][2])/12
   oval(rect,c.destination,c.floor-14,1.15*r.spec.arena.unit*(1+.15*(1-fade)),8,wind,.6*fade)
  end
  if c.key=='FK01' then
   for i,w in ipairs(c.card.active_windows) do
    rect(r.boss.x-34+i*10,r.boss.y-169,6,4,c.t>=w[1] and ink or white,.93)
   end
  elseif c.key=='FK07' and c.t<c.card.recovery[1] then
   rect(r.boss.x-14,r.boss.y-174,10,6,wind,.92)
   rect(r.boss.x+4,r.boss.y-174,10,6,fire,.92)
  end
 end
 return function(f,s,r,spec,mode,profile)
  local v,b,parent=f.endgameRun,r.boss,r.cast
  local c=parent and parent.child
  local recover=c and c.t>=c.card.recovery[1]
  v.stage,v.stageName=r.stage,labels[r.stage]
  v.phase=r.status=='clear' and 'clear' or recover and 'recover' or r.phase
  v.tick,v.card=parent and parent.t or r.age-r.phaseAt,parent and parent.key
  v.hint=prompt(s,r,parent,c)
  if parent and parent.second then
   v.variant,v.child,v.childTick=parent.variant,c.key,c.t
   v.chain={spec.cards.FK03.title,spec.cards[parent.second].title}
   local hits=parent.chainHits[s.actors[s.active]]
   v.chainResult={}
   for i,window in ipairs(parent.card.active_windows) do
    local damage=hits and hits[i]
    local resolved=parent.t>=window[2]
    v.chainResult[i]={contact=damage~=nil,damage=damage or resolved and 0 or nil}
   end
  end
  if r.phase=='enter' then v.dialogue='まずは一歩、剣の外へ出てみろ。' end
  if r.phase=='phase' then v.dialogue=r.stage==2 and '次は二本の刃を見ておけ。' or '低い一撃のあとが肝心だ。' end
  if r.status=='clear' then v.dialogue='いい間合いだった。風の読み方を覚えたな。' end
  f.boss={name=spec.name,hp=b.hp,maxhp=b.maxhp,x=b.x,y=b.y,dir=b.dir,phase=v.phase,
   label=parent and parent.title or v.stageName}
  if r.status=='failed' then return end
  local back={draws={}}
  if mode=='rect' and s.packRectArt then
   back.rectIndex,back.rectBatches={},f.rectBatches or {}
   f.rectBatches=back.rectBatches
  end
  blades(back,s,r,c,mode,profile)
  table.move(f.draws,1,#f.draws,#back.draws+1,back.draws)
  f.draws=back.draws
  if c then cues(painter(f,s.camera),r,c,v) end
  local cross=c and c.key=='FK04' and c or parent and parent.crossPreview or r.slashPreview and r.slashPreview.key=='FK04' and r.slashPreview
  if cross then
   crossCue(painter(f,s.camera),r,cross,v)
   if v.crossPreview then v.hint=hints.FK04 end
  end
  if r.slashPreview and r.slashPreview.key=='FK01' then
   local g=M.cues(r,r.slashPreview)[1].area
   slashOutline(painter(f,s.camera),g)
   v.slashPreview={left=g.left,right=g.right,top=g.top,bottom=g.bottom}
   v.hint=hints.FK01
  end
  f.commands=#f.draws
 end
end
