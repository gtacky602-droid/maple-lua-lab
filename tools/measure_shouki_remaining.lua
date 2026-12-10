-- One call advances the independent measured controller; the normal frame entry is retained.
return function(C,controller,listen,ctx,s,w,spec,key,variant,dir,packed)
 local a=s.actors[1]
 a.x=480+dir*147;a.y=variant=='upper' and 355 or 480
 local transitions={WN07='overload',WN08='rise',WN16='failure',WN17='collapse'}
 w.cast=nil;w.rest=1;w.shield=100;w.autoAt=100000
 local seen={}
 local function findEntry(fn)
  if seen[fn] then return end;seen[fn]=true
  for i=1,100 do
   local n,v=debug.getupvalue(fn,i);if not n then break end
   if type(v)=='function' then
    if n==(packed and 'L' or 'posture') and debug.getinfo(v,'u').nparams==5 then return v end
    local found=findEntry(v);if found then return found end
   end
  end
 end
 local desired=transitions[key] or (tonumber(key:sub(3))>=9 and 'p2' or 'p1')
 local enter=assert(findEntry(controller.finish));enter(s,w,spec,desired)
 assert(w.stage==desired)
 w.rest=1
 w.trialResult={}
 if key=='WN16' then w.failed={id=key,move=spec.moves[key],hits={}} end
 if not transitions[key] then
  local index=w.stage=='p1' and 1 or 2
  for i,id in ipairs(spec.orders[index]) do if id==key then w.index=i end end
  if key=='WN01' then
   w.elementIndex=variant=='cryo' and 1 or 0
   if variant=='suppressed' then w.suppressed[dir<0 and 'left' or 'right']=10000 end
  end
  controller.finish(s,w,spec,1/60)
  assert(w.cast and w.cast.id==key,key)
 end
 local function clip(l,t,r,b)
  return {math.max(0,l),math.max(0,t),math.min(960,r),math.min(540,b)}
 end
 return function(t,fit)
  s.t=t/60
  local actual=listen(s,w,spec)
  local f=C.frame(s,'sprite','h64c32');local drawn={};local trueBoxes={}
  for _,b in ipairs(actual) do
   local r=clip(b[1],b[2],b[3],b[4])
   if r[3]>r[1] and r[4]>r[2] then trueBoxes[#trueBoxes+1]=r end
  end
  local i=1;local warnings={};local floors={};local shotTell=false
  while i<=#f.draws do
   local d=f.draws[i]
   if d.kind=='rect' and ((key=='WN03' and d.color=='#a1f6d9') or (key=='WN10' and d.color=='#e9c7ff')) then shotTell=true end
   if d.kind=='rect' and d.color=='#f8a9db' then
    local endcap=f.draws[i+3]
    assert(endcap and endcap.color==d.color,'incomplete rim')
    drawn[#drawn+1]={d.x+s.camera,d.y,d.x+s.camera+d.w,endcap.y+endcap.h}
    i=i+4
   else
    if d.color=='#ff9966' or d.color=='#99eaff' then
     floors[#floors+1]={d.x+s.camera,d.y,d.w,d.h}
    end
    i=i+1
   end
  end
  for _,v in ipairs(f.weeklyBoss.warnings or {})do warnings[#warnings+1]=v.starts end
  local floorShapes={}
  for _,p in ipairs(w.floors)do floorShapes[#floorShapes+1]={p.x-p.width/2,spec.floorY-5,p.width,10} end
  local runs,width
  if packed and fit then runs,width=ctx.fitForeground(f,5504) end
  return trueBoxes,drawn,warnings,floors,floorShapes,runs,width,f.weeklyBoss.damageable,a.hp,shotTell
 end
end
