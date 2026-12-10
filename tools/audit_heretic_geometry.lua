-- Isolate the actual Heretic damage submissions and production hazard draw commands.
return function(ctx,loadModule,up,s,b,spec,key,packed)
 local attacks=loadModule('weekly-heretic-attacks')(ctx)
 local boss=loadModule('weekly-heretic')(ctx,attacks)
 local impactName,insideName=packed and 'K' or 'impact',packed and 'S' or 'inside'
 local impact=up(attacks.tick,impactName)
 local inside=up(impact,insideName)
 local hit,cache={},{}
 local projectile=false
 for i=1,100 do
  if debug.getupvalue(attacks.tick,i)==impactName then
   debug.setupvalue(attacks.tick,i,function(s,w,c,group,...)
    projectile=type(group)=='string' and group:sub(1,4)=='shot'
    impact(s,w,c,group,...)
    projectile=false
   end)
   break
  end
 end
 for i=1,100 do
  if debug.getupvalue(impact,i)==insideName then
   debug.setupvalue(impact,i,function(_,zone)
    local k=table.concat({zone.lo,zone.hi,zone.y,zone.h,projectile and 1 or 0},',')
    local row=cache[k]
    if not row then
     local p={x=(zone.lo+zone.hi)/2,y=zone.y-zone.h/2,hp=1}
     local l,r,t,bottom
     for x=0,959 do
      p.x=x+.5
      if inside(p,zone) then l=l or x;r=x+1 end
     end
     p.x=(zone.lo+zone.hi)/2
     -- Projectile verdicts sweep the body and extend feet down by 78px.
     -- Sample the expanded predicate before reducing it to its world-space attack.
     for y=-128,667 do
      p.y=y+.5
      if inside(p,zone) then t=t or y;bottom=y+1 end
     end
     if projectile and bottom then bottom=bottom-78 end
     row=l and t and bottom>0 and t<540 and {l,t,r-l,bottom-t} or {}
     cache[k]=row
    end
    if #row>0 then hit[#hit+1]=row end
    return false
   end)
   break
  end
 end
 local draw=up(boss.observe,packed and 'aj' or 'hazards')
 local w={primary=b,anchors={},clock=0,form=2,trialId=1}
 local c=up(up(boss.finish,packed and 'ac' or 'tick'),packed and 'Y' or 'start')(s,w,spec,key)

 return function(t)
  c.t=t;hit={}
  if t>0 then attacks.tick(s,w,spec,c) end
  local f={draws={}}
  draw(f,s,spec,c)
  local damage,warning={},{}
  for _,d in ipairs(f.draws) do
   local row={d.x+s.camera,d.y,d.w,d.h}
   if d.opacity==.23 or (d.opacity==.82 and row[1]+row[3]>.5 and row[1]<959.5 and row[2]+row[4]>.5 and row[2]<539.5) then damage[#damage+1]=row
   elseif d.opacity==.53 then warning[#warning+1]=row end
  end
  return t,hit,damage,warning
 end,0,c.move.total-1
end
