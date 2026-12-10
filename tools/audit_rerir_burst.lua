-- Exercise live walking/jumping, personal pickups, final damage and actual submitted attack rectangles.
return function(C,exp,key,side,target,reaction,delay,dodge)
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,exp,'quest')
 C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
 C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:extreme:troupe')
 local r=s.endgameRun;local a=s.actors[1];s.actors[2].hp=0
 r.phase='ready';r.stage=2;r.rest=0;r.normals=r.spec.trials.normalBetween
 r.trials[1]=key=='RR09' and 'queued' or 'done'
 if key=='RR13' then r.trials[2]='queued' end
 a.x,a.y,a.vy,a.ground,a.inv=480+side*80,480,0,true,0
 while not r.cast do C.step(s,1/60,{}) end
 local c=r.cast;assert(c.key==key)
 local out={takes={},hits={},danger={},boundaries={},shield={},events={}}
 local function span(list,t)
  if #list>0 and list[#list][2]==t-1 then list[#list][2]=t else list[#list+1]={t,t} end
 end
 return function(fit,finish)
  local stop=finish or 1020
  while c.t<=stop do
   local t=c.t
   if t>=959 then
    local f=C.frame(s,'sprite','h64c32')
    local v=f.endgameRun
    local active,warn=false,false
    for _,z in ipairs(v.areas) do if z.final then
     if z.active then active=true else warn=true end
    end end
    if active then span(out.danger,t) end
    local boxes={};local tones={}
    local guard=false
    for _,d in ipairs(f.draws) do
     local old=d.color=='#be4468' and d.w==6 and d.h==434
     local now=d.color=='#d8597b' or d.color=='#ff769f'
     if old or now then
      boxes[#boxes+1]={d.x,d.y,d.w,d.h};tones[#tones+1]=old and (d.opacity==.83 and 'hit' or 'tell') or (d.color=='#ff769f' and 'hit' or 'tell')
     end
     if d.color=='#ffe1a1' and d.opacity==.8 and d.w==5 then guard=true end
    end
    if guard then span(out.shield,t) end
    if #boxes>0 then
     local last=out.boundaries[#out.boundaries]
     if last and last.last==t-1 and last.tone==tones[1] then
      assert(#last.box==#boxes)
      for i,box in ipairs(boxes) do for j=1,4 do assert(box[j]==last.box[i][j]) end end
      last.last=t
     else out.boundaries[#out.boundaries+1]={first=t,last=t,tone=tones[1],box=boxes} end
     for _,tone in ipairs(tones) do assert(tone==tones[1]) end
    end
    if t==1008 then
     out.protected=v.protected;out.damage=out.hpBefore-a.hp
     if v.trialResult then out.reported=v.trialResult.damage;assert(out.damage==out.reported) end
     out.hint=v.hint
     out.hpAfter=a.hp;out.x=a.x;out.y=a.y
    end
    if fit then fit(t,f,out) end
   end
   if t==stop then return out end
   local input={}
   if t>=120+reaction+delay and c.collected<target then
    local p
    for _,pickup in ipairs(c.pickups) do if not pickup.owner then p=pickup;break end end
    if p then
     local dx=p.x-a.x;input.left,input.right=dx< -2,dx>2
     input.jump=p.y<400 and math.abs(dx)<100
     if input.jump and a.ground and a.y>440 then C.action(s,'jump') end
     if p.y>400 and a.ground and a.y<450 then C.action(s,'drop') end
    end
   end
   if dodge and t==1003 then C.action(s,'dodge') end
   if t==1007 then out.hpBefore=a.hp;out.inv=a.inv end
   local hp=a.hp
   C.step(s,1/60,input)
   if a.hp<hp then out.hits[#out.hits+1]={c.t,hp-a.hp} end
   if c.collected>#out.takes then out.takes[#out.takes+1]={c.t,a.x,a.y} end
   if c.t==1008 then
    for _,e in ipairs(s.events) do
     if e.cast==c.serial and e.tick==1008 and (e.kind=='stygian:rerir:'..key..':collapse' or e.kind=='stygian:rerir:'..key..':protected') then
      out.events[#out.events+1]={e.kind,e.value}
     end
    end
   end
  end
 end
end
