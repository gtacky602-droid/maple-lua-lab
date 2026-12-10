-- Replay the live move/renderer. Intercept the production hit boxes at the
-- point of contact; preserve the separate view path and submitted rectangles.
return function(C,G,moveFactory,viewFactory,spec,key,dir,collect)
 local ctx=setmetatable({combatEvent=function(s) s.events[#s.events+1]={} end,
  drawFieldDisplayArt=function()end,drawBossPose=function()end},{__index=C})
 local moves=moveFactory(ctx,G)
 local view=viewFactory(ctx,G,moves)
 local a={id=1,x=dir<0 and 220 or 740,y=spec.arena.floor,hp=100,ground=true}
 local s={active=1,actors={a},camera=0,t=0,events={}}
 local b={hp=100,maxhp=100,id=2,x=480,y=spec.arena.floor,dir=dir}
 local r={boss=b,spec=spec,rules={damageScale=1},serial=0,stage=1,age=0,phase='cast',status='fighting'}
 local c=moves.begin(s,r,key);r.cast=c
 local contact=G.bodyContact
 local hits,observing,output
 G.bodyContact=function(g,actor)
  if observing then return contact(g,actor) end
  assert(g.kind=='rect')
  hits[#hits+1]={g.left,g.top,g.right-g.left,g.bottom-g.top}
  return false
 end
 local draw=G.drawShape
 local outlines
 G.drawShape=function(rect,g,color,active,lock)
  local part={}
  draw(function(...)
   local before=#output.draws;rect(...)
   if #output.draws>before then local d=output.draws[#output.draws];part[#part+1]={d.x,d.y,d.w,d.h} end
  end,g,color,active,lock)
  outlines[#outlines+1]={part=part,last=#output.draws,shape={g.left,g.top,g.right-g.left,g.bottom-g.top}}
 end
 return function(t)
  c.t=t;s.t=t/60;hits={};outlines={};observing=false
  if collect and c.data.markWindow and t>=c.data.markWindow[1] then
   local p=c.marks[c.collected+1]
   if p then a.x,a.y=p.x,p.y end
  end
  moves.tick(s,r,c)
  observing=true
  local f={endgameRun={},draws={}};output=f
  view(f,s,r,spec,'sprite','h48c32')
  local damage={}
  for i,group in ipairs(outlines) do
   if f.endgameRun.areas[i].active then
    local last=group.last
    for j=last+1,last+2 do
     local d=f.draws[j]
     assert(d and ((d.color=='#397482' and d.opacity==.35) or (d.color=='#f0ffde' and d.opacity==.91)))
     damage[#damage+1]={d.x,d.y,d.w,d.h}
    end
   end
  end
  return hits,damage,outlines,c.untilTick,c.collected,c.drop and c.drop.at,c.recover
 end
end
