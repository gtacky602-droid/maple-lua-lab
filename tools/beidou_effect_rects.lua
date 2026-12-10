return function(f,b,camera)
 local m=b.move
 if not m then return {} end
 local start=nil
 for i,d in ipairs(f.draws) do
  if d.kind=='rect' and d.x==m.lo-camera and d.y==m.ground-m.height and d.w==m.hi-m.lo and d.h==3 then start=i;break end
 end
 local indices={}
 if start then
  local hue=f.draws[start].color
  for i=start,#f.draws do
   local d=f.draws[i]
   if d.kind~='rect' or(d.color~=hue and d.color~='#f0ddff') then break end
   indices[#indices+1]=i
  end
 end
 return indices
end
