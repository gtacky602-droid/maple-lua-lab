return function(ctx,checkpoint,fixture)
 local C=ctx.C
 local s,e,poseArt,customSetup,poses,verify
 if fixture then
  s,e,poseArt,customSetup,poses,verify=fixture(ctx,checkpoint)
 else
  s=C.restore(checkpoint,8)
  C.action(s,'story_accept:liyue-market-opening')
  C.enterStoryNode(s,'liyue-quarry-storage')
  local a=s.actors[s.active];a.x,a.y=658,312
  C.action(s,'story_collect');assert(s.railTrip)
  for i=1,200 do C.step(s,1/60,{}) end
  for _,enemy in ipairs(s.enemies) do if enemy.spawnId=='liyue-quarry-storage-keeper' then e=enemy end end
  assert(e and e.maxhp==70)
  poseArt=C.quarryKeeperSheetArt
  poses={'idle','dormant','wake','windup','strike','stagger'}
 end
 local a=s.actors[s.active]
 ctx.bind(s)
 local function compare(a,b)
  assert(#a==#b,'different counts '..#a..' '..#b)
  for i,r in ipairs(a) do
   for j=1,5 do assert(r[j]==b[i][j],'different pixel run at '..i..','..j) end
  end
 end
 local states={idle={220,0,0},dormant={420,0,0},wake={80,0,0},windup={100,1,0},strike={100,0,3.25},stagger={100,0,2.9}}
 local oldPaint,newPaint=ctx.makePainter(),ctx.makePainter()
 local function setup(pose,dir,shift)
  if customSetup then return customSetup(pose,dir,shift) end
  local st=states[pose]
  e.x=1220+shift
  e.warning,e.cd=st[2],st[3]
  a.x,a.y=e.x+dir*st[1],480
  s.camera=740
 end
 local function frame(enabled)
  C.nativeQuarryBody=enabled
  local f=C.frame(s,'sprite','h64c32');C.nativeQuarryBody=nil
  return f
 end
 local function fitPair(f,g)
  local w0,b0,p0=ctx.getFitState()
  local before,w=ctx.fit(f,5504)
  local wb,bb,pb=ctx.getFitState()
  ctx.setFitState(w0,b0,p0)
  local after,ww=ctx.fit(g,5504)
  local wa,ba,pa=ctx.getFitState()
  assert(w==ww and wb==wa and bb==ba and pb==pa)
  compare(before,after)
  return before,w,after
 end
 local function sample(pose,dir,shift,tick)
  setup(pose,dir,shift);s.t=tick/60
  local f,g=frame(false),frame(true)
  assert(#f.draws>#g.draws)
  local marker;for _,d in ipairs(g.draws) do if d.kind=='quarry_body' then marker=d end end
  assert(marker and marker.profile==poseArt[pose].profiles.h48c32)
  local original,width,actual=fitPair(f,g)
  local w1,w2=oldPaint(original),newPaint(actual);assert(w1==w2)
  if verify then
   local oldN=verify(f,false,pose);local newN=verify(g,true,pose);assert(oldN==newN)
   return {#marker.profile.runs,#f.draws,#g.draws,#actual,width,w1,oldN}
  end
  return {#marker.profile.runs,#f.draws,#g.draws,#actual,width,w1}
 end
 local function challenge(pose,dir,shift,width)
  setup(pose,dir,0)
  local f,g=frame(false),frame(true)
  local marker
  for _,d in ipairs(g.draws) do if d.kind=='quarry_body' then marker=d end end
  -- Move the original body and marker by the same transform before drawing. Lights
  -- are checked separately in the full frame; use the original producer for clipping cases.
  local left=(shift or 0)
  local x=left+marker.w*(marker.flip and 1-poseArt[pose].anchorX or poseArt[pose].anchorX)
  local raw={draws={}};C.drawFieldDisplayArt(raw,poseArt[pose],x,e.y,marker.h,'rect','h48c32',marker.flip)
  marker.x=x-(marker.flip and 1-poseArt[pose].anchorX or poseArt[pose].anchorX)*marker.w
  local view={draws={marker}}
  local old=ctx.raster(raw,width,width*9//16)
  for i=1,3 do compare(old,ctx.raster(view,width,width*9//16)) end
 end
 local function speed(enabled,pattern,count)
  local times={};local total=0
  for t=1,count do
   local pose=poses[1+(math.floor((t-1)/16)%#poses)]
   setup(pose,1,pattern=='moving' and (t/4)%24 or 0)
   local start=os.clock()
   local f=frame(enabled)
   local runs,width=ctx.fit(f,5504)
   times[t]=(os.clock()-start)*1000
   total=total+#runs;assert(width==640)
  end
  return times,total
 end
 local function screenshot(pose)
  setup(pose,1,0)
  local f,g=frame(false),frame(true)
  local before,width=fitPair(f,g)
  return before,width
 end
 local function natural(tick)
  if tick==1 then
   setup(poses[1],-1,0)
   a.x=e.x-145;s.holdAllyFire=true
  end
  local f,g=frame(false),frame(true)
  local old,w,new=fitPair(f,g)
  local cost1,cost2=oldPaint(old),newPaint(new);assert(cost1==cost2)
  local p='offscreen'
  for _,d in ipairs(g.draws) do if d.kind=='quarry_body' then
   for key,obj in pairs(poseArt)do if obj.profiles.h48c32==d.profile then p=key end end
  end end
  if fixture and p~='offscreen' then
   p=p:gsub('Fresh$',''):gsub('Worn$','')..(e.hp<=e.maxhp*.4 and '/scuffed' or '/shield')
  end
  local result={tick,p,a.hp,e.hp,s.camera,w,#old,cost1}
  C.step(s,1/60,{})
  return result
 end
 return sample,challenge,speed,screenshot,natural
end
