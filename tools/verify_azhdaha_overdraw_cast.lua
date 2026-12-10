return function(ctx,s,w,cast,identify,candidate,side,walk)
 local C=ctx.C
 local frames={}
 local seen={}
 local baselinePainter,chosenPainter=ctx.makePainter(),ctx.makePainter()
 for t=0,cast.move.total-1 do
  if t>0 then C.step(s,1/60,{left=walk and side<0 and t>54,right=walk and side>0 and t>54}) end
  assert(w.cast==cast and cast.t==t)
  local f=C.frame(s,'sprite','h64c32')
  assert(f.weeklyBoss.moveslot=='WZ11.cryo')
  local prv=os.clock()
  local current,width=ctx.fit(f,5504)
  local baselineTime=os.clock()-prv
  local pose=identify(f)
  prv=os.clock()
  local boxes,decision,cells,needed=candidate(f,960,540,5504)
  local ms=os.clock()-prv
  if width>=192 then boxes=nil;decision='native-wide' end
  local native192=ctx.raster(f,192,108)
  if boxes then
   local ref=ctx.rawCells
   local check={}
   for _,b in ipairs(boxes) do
    for y=b[2]/5,(b[2]+b[4])/5-1 do
     for x=b[1]/5,(b[1]+b[3])/5-1 do
      local pixel=y*192+x
      assert(not check[pixel] or #b[5]~=9 or b[5]:sub(-2)=='ff','translucent overdraw')
      check[pixel]=b[5]
     end
    end
   end
   for i=0,192*108-1 do assert(check[i]==ref[i],'pixel '..i) end
  end
  if not seen[pose] then
   seen[pose]=true
   local other,reason=candidate(f,1366,768,5504)
   assert(other==nil and reason=='viewport')
   local low,why=candidate(f,960,540,1)
   assert(low==nil and (why=='capacity' or why=='alpha'))
   local slot=f.weeklyBoss.moveslot;f.weeklyBoss.moveslot='WZ11'
   local off,note=candidate(f,960,540,5504);f.weeklyBoss.moveslot=slot
   assert(off==nil and note=='attack')
  end
  frames[#frames+1]={tick=t,pose=pose,decision=decision,
   selectedWidth=boxes and 192 or width,selectedCount=boxes and #boxes or #current,
   baselineWidth=width,baselineCount=#current,native192=#native192,candidateCount=needed,
   baselineWrites=baselinePainter(current),selectedWrites=chosenPainter(boxes or current),
   baselineMs=baselineTime*1000,candidateMs=ms*1000,hp=s.actors[1].hp,x=s.actors[1].x,
   y=s.actors[1].y,phase=f.weeklyBoss.phase}
 end
 return frames
end
