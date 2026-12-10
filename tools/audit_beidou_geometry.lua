return function(C,start,controller,geometry,effects,spec)
 local G=setmetatable({},{__index=geometry})
 local predicate
 G.eachContact=function(_,_,_,collides)predicate=collides end
 local D=controller(C,G)
 return function(mode,key,dir,edge)
  local s,r,b,a=start(mode,key,dir,edge,false)
  local rows={}
  local seen=b.move
  for t=0,300 do
   if b.move~=seen then
    if key=='feint' and b.phase=='tell' and b.move and b.move.key=='overhead' then seen=b.move else break end
   end
   local m=b.move
   local f={draws={},endgameRun={}}
   D.observe(f,s,r,spec,'sprite','h48c32')
   local list=effects(f,b,s.camera)
   local bounds=nil
   for _,i in ipairs(list) do
    local d=f.draws[i];local x=d.x+s.camera
    if not bounds then bounds={x,d.y,x+d.w,d.y+d.h} else
     bounds={math.min(bounds[1],x),math.min(bounds[2],d.y),math.max(bounds[3],x+d.w),math.max(bounds[4],d.y+d.h)}
    end
   end
   local flags={}
   if predicate then
    local lo,hi,y=m.lo,m.hi,m.ground-m.height
    for _,point in ipairs({{lo-1,480},{lo,480},{(lo+hi)/2,480},{hi,480},{hi+1,480},{lo,y-1},{lo,y},{lo,y+.01},{lo,481}}) do
     flags[#flags+1]=predicate({x=point[1],y=point[2]}) and 1 or 0
    end
   end
   rows[#rows+1]={t,b.phase,b.tick,b.span,m.key,m.lo,m.hi,m.ground-m.height,m.ground,#list,
    list[1] and f.draws[list[1]].color or '',bounds or false,predicate~=nil,flags}
   predicate=nil
   D.finish(s,r,spec,1/60)
  end
  return rows
 end
end
