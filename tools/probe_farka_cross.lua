return function(C,xp,kind,origin,side,distance,place,reaction,lag,policy,full,save)
 local s=C.new(12);C.action(s,'story_start');C.grantExp(s,xp,'quest')
 C.enterStoryNode(s,'mond-town');C.action(s,'story_accept:stygian-farka-commission')
 C.enterStoryNode(s,'mond-stygian-dual-court');C.action(s,'stygian_start:farka:hard:troupe')
 local r=s.endgameRun;local a=s.actors[s.active];local floor=r.spec.arena.floor
 local chain=kind=='chain'
 r.phase,r.rest,r.stage,r.index,r.nextChain='ready',0,chain and 3 or 2,chain and 2 or 1,'A'
 C.step(s,1/60,{})
 local prev=r.cast;assert(prev.key==(chain and 'FK07' or 'FK03'))
 local anchor=chain and r.spec.timing.chainAt-43 or prev.card.total_ticks-70
 while prev.t<anchor do C.step(s,1/60,{}) end
 -- Put the already landed previous move at a controlled arena fixture before the reservation.
 r.boss.x,r.boss.y,r.boss.dir=origin,floor,side
 prev.child.x,prev.child.destination,prev.child.floor=origin,origin,floor
 local x=math.max(40,math.min(920,origin+side*distance))
 local y,vy,ground=floor,0,true
 if place=='air' then y,vy,ground=floor-90,100,false
 elseif place=='platform' then
  local best=nil
  for _,p in ipairs(s.platforms) do
   if p.y<floor then
    local px=math.max(p.x+6,math.min(p.x+p.w-6,x))
    if not best or math.abs(px-x)<math.abs(best[1]-x) then best={px,p.y} end
   end
  end
  assert(best,'no raised ledge');x,y=best[1],best[2]
 end
 a.x,a.y,a.vy,a.ground=x,y,vy,ground
 local initial={a.x,a.y,a.hp,r.boss.x}
 local frames,hits={},{}
 local cue,target,due,first,last,seenCast,locked,firstArea=nil,nil,nil,nil,nil,false,nil,nil
 local lastHp=a.hp;local nextParent=chain and prev or nil
 for tick=0,480 do
  local parent=r.cast;local c=parent and parent.child
  local isCross=c and c.key=='FK04'
  if isCross then seenCast=true;nextParent=parent end
  if seenCast and (r.cast~=nextParent or not isCross) then break end
  if isCross and c.t>=c.card.recovery[1]+2 then break end
  local f,v
  if full or not cue and (isCross or r.slashPreview or (parent and parent.crossPreview)) then
   f=C.frame(s,'sprite','h64c32');v=f.endgameRun
  end
  local shape=v and v.crossPreview
  if not cue and (shape or isCross and v and v.areas and #v.areas>0) then
   local l,h
   if shape then l,h=shape.left,shape.right
   else
    for _,z in ipairs(v.areas) do l=l and math.min(l,z.left) or z.left;h=h and math.max(h,z.right) or z.right end
   end
   firstArea={l,h};cue=tick;due=cue+reaction+lag
   if l-11<40 then target=h+11 elseif h+11>920 then target=l-11
   else target=math.abs(a.x-l+11)<math.abs(a.x-h-11) and l-11 or h+11 end
   if a.x+8<l or a.x-8>h then target=a.x end
  end
  local age=isCross and c.t or -1
  local w=isCross and c.card.active_windows
  if w and age==w[1][1] then first=tick end
  if w and age==w[2][2]-1 then last=tick end
  if a.hp~=lastHp then hits[#hits+1]={tick,age,lastHp,a.hp,a.x,a.y};lastHp=a.hp end
  if full then
   local row={sample=isCross and c.sampleTicks and c.sampleTicks[c.t] or {},tick=tick,age=age,hp=a.hp,ax=a.x,ay=a.y,bx=r.boss.x,by=r.boss.y,dir=r.boss.dir,rects={},risks={}}
   local source=isCross and c or parent and parent.crossPreview or r.slashPreview
   if source and source.key=='FK04' then
    row.x,row.y,row.facing,row.unit=source.x,source.y,source.dir,r.spec.arena.unit
    row.windows=source.card.active_windows
    row.board={r.spec.arena.left,r.spec.arena.right}
   end
   if shape then row.preview={shape.left,shape.right,shape.top,shape.bottom,shape.dir,shape.chain} end
   if f then
    for _,d in ipairs(f.draws) do
     if d.kind=='rect' and (d.color=='#d2a65a' or d.color=='#ffad73' or d.color=='#80e8d7') then
      row.rects[#row.rects+1]={d.x+s.camera,d.y,d.w,d.h,d.color}
     end
    end
   end
   if isCross then
    for i,z in ipairs(v.areas or {}) do if z.active then row.risks[#row.risks+1]=z.index end end
   end
   frames[#frames+1]=row
   if save and (tick==cue or isCross and (age==0 or age==w[1][1] or age==w[2][1])) then
    save(tick,age,C.frame(s,'rect','h48c32'))
   end
  end
  local input={}
  if due and tick>=due and target and policy~='idle' then
   if math.abs(a.x-target)>2 then input.left=a.x>target;input.right=a.x<target end
   if policy=='walk-dodge' and tick==due+1 then C.action(s,'dodge') end
   if policy=='walk-jump' and tick==due then C.action(s,'jump') end
  end
  C.step(s,1/60,input)
 end
 assert(first and last and firstArea,'no attack or warning')
 return {frames=frames,initial=initial,cue=cue,first=first,last=last,firstArea=firstArea,target=target,hits=hits,finalHP=a.hp}
end
