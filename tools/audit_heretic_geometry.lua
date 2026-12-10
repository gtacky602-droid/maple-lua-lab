-- Isolate the actual Heretic damage submissions and production hazard draw commands.
return function(ctx,loadModule,up,s,b,spec,key)
 local attacks=loadModule('weekly-heretic-attacks')(ctx)
 local boss=loadModule('weekly-heretic')(ctx,attacks)
 local impact=up(attacks.tick,'impact')
 local inside=up(impact,'inside')
 local hit,cache={},{}
 for i=1,100 do
  if debug.getupvalue(impact,i)=='inside' then
   debug.setupvalue(impact,i,function(_,zone)
    local k=table.concat({zone.lo,zone.hi,zone.y,zone.h},',')
    local row=cache[k]
    if not row then
     local p={x=(zone.lo+zone.hi)/2,y=zone.y-zone.h/2,hp=1}
     local l,r,t,bottom
     for x=0,959 do
      p.x=x+.5
      if inside(p,zone) then l=l or x;r=x+1 end
     end
     p.x=(zone.lo+zone.hi)/2
     for y=0,539 do
      p.y=y+.5
      if inside(p,zone) then t=t or y;bottom=y+1 end
     end
     row=l and t and {l,t,r-l,bottom-t} or {}
     cache[k]=row
    end
    if #row>0 then hit[#hit+1]=row end
    return false
   end)
   break
  end
 end
 local draw=up(boss.observe,'hazards')
 local w={primary=b,anchors={},clock=0,form=2,trialId=1}
 local c=up(up(boss.finish,'tick'),'start')(s,w,spec,key)
 assert(#c.move.shots==0,'Projectiles require their own swept-contact geometry')
 return function(t)
  c.t=t;hit={}
  if t>0 then attacks.tick(s,w,spec,c) end
  local f={draws={}}
  draw(f,s,spec,c)
  local damage,warning={},{}
  for _,d in ipairs(f.draws) do
   local row={d.x+s.camera,d.y,d.w,d.h}
   if d.opacity==.23 then damage[#damage+1]=row
   elseif d.opacity==.53 then warning[#warning+1]=row end
  end
  return t,hit,damage,warning
 end,0,c.move.total-1
end
