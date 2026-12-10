-- Each trial uses one public drawing to choose a walking destination.
return function(C, checkpoint, id, px, platform, reaction, delay, still, sampleLag)
 local s=C.restore(checkpoint,16)
 C.enterStoryNode(s,'andrius-wolf-ring')
 local w,spec=C.currentWeeklyBoss(s)
 w.phase,w.stage,w.index,w.cast='combat','P2',id=='WA08' and 2 or 3,nil
 w.awakened,w.transitioned=true,true
 w.primary.x=480
 local a=s.actors[1]
 s.active=1;s.actors[2].hp=0
 a.x,a.y,a.ground,a.inv,a.hp=px,platform and spec.platforms[2].y or 480,true,0,a.maxhp
 local cue,locked,marks,dest,firstInput,clear,lines
 local hits={}
 local jumpAt,overhead,approach,dropAt
 local function inside(x)
  if id=='WA08' then return x>lines[1]-34 and x<lines[2]+34 end
  for _,m in ipairs(marks) do if math.abs(x-m)<35 then return true end end
  return x<95 or x>865
 end
 for f=1,(id=='WA08' and 342 or 217) do
  if not dest then
   local frame=C.frame(s,'sprite','foreground')
   local pending,lo,hi={},nil,nil
   local rain={};local icicles=0
   for _,d in ipairs(frame.draws) do
    if id=='WA09' and d.kind=='rect' and d.w==9 and d.h==7 and d.y==250 and d.color=='#74ddff' then icicles=icicles+1 end
    if d.kind=='rect' and d.w==9 and d.h==3 then
     if id=='WA08' and d.color=='#b9f4d966' and d.y==452 and d.x>=0 and d.x<960 then
      lo=math.min(lo or d.x,d.x);hi=math.max(hi or d.x+9,d.x+9)
     elseif id=='WA09' and d.color=='#74ddff' and math.abs(d.y-(a.y-4))<1 then
      if #pending>0 and d.x~=pending[#pending]+16 then pending={} end
      pending[#pending+1]=d.x
      if #pending==4 then
       -- Packed R501 uses the same blue for its two persistent edge strips.
       if math.abs(pending[1]-40)>.01 and math.abs(pending[1]-867.2)>.01 then rain[#rain+1]=pending[1]+25 end
       pending={}
      end
     end
    end
   end
   if icicles==3 then cue=cue or f end
   if lo or #rain==3 then
    cue=cue or f;locked=f;lines=lo and {lo,hi};marks=rain
    if id=='WA08' then
     for _,surf in ipairs(frame.platforms) do
      if surf.y<480 and a.x>=surf.x and a.x<=surf.x+surf.w then overhead=true end
     end
    end
    for x=22,938 do
     if not inside(x) and (not dest or math.abs(x-a.x)<math.abs(dest-a.x)) then dest=x end
    end
    assert(dest,'no visible walk destination')
   end
  end
  if overhead and not still and firstInput and not approach then
   local draws=C.frame(s,'sprite','foreground').draws
   for _,d in ipairs(draws) do
    if d.kind=='rect' and d.color=='#b9f4d9' and d.w==12 and d.h==48 and d.y==428 then
     if (dest>a.x and d.x+6<=a.x+80) or (dest<a.x and d.x+6>=a.x-80) then approach=f end
    end
   end
  end
  local input={}
  if not still and cue and f>=cue+reaction+delay+sampleLag and inside(a.x) then
   firstInput=firstInput or f;input.left=dest<a.x;input.right=dest>a.x
   if overhead and not platform and not jumpAt then
    C.action(s,'jump');jumpAt=f
   end
  end
  if overhead and firstInput then
   if not approach or f<approach+reaction+delay+sampleLag then input.left=false;input.right=false
   elseif not dropAt then C.action(s,'drop');dropAt=f end
  end
  if jumpAt and f-jumpAt<36 then input.jump=true end
  local old=a.hp
  C.step(s,1/60,input)
  if a.hp<old then hits[#hits+1]={frame=f,damage=old-a.hp,x=a.x,y=a.y} end
  if dest and not inside(a.x) and not clear then clear=f end
 end
 assert(cue and w.cast and w.cast.move.id==id,'fixture or cue mismatch '..id)
 return {id=id,x=px,platform=platform,reaction=reaction,delay=delay,still=still,sampleLag=sampleLag,cue=cue,
  locked=locked,jump=jumpAt,boltNear=approach,drop=dropAt,marks=marks,lines=lines,dest=dest,decision=firstInput,input=(overhead and platform) and dropAt or firstInput,clear=clear,hits=hits,hp=a.hp}
end
