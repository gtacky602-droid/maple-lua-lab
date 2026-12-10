-- Listen at the controller's real per-actor contact predicate, leaving HP handling intact.
return function(controller,packed)
 local seen={}
 local function search(fn)
  if seen[fn] then return end
  seen[fn]=true
  for i=1,100 do
   local n,v=debug.getupvalue(fn,i)
   if not n then break end
   if type(v)=='function' then
    if n==(packed and 'aB' or 'damage') then
     for j=1,100 do
      local k,f=debug.getupvalue(v,j)
      if not k then break end
      if k==(packed and 'aP' or 'inside') then return v,j,f end
     end
    end
    local target,idx,check=search(v)
    if target then return target,idx,check end
   end
  end
 end
 local target,idx,check=search(controller.finish)
 assert(target,'missing Shouki hit predicate')
 local box=nil
 debug.setupvalue(target,idx,function(a,b)
  local l,r,t,base=b.lo,b.hi,b.y-b.h,b.y+5
  local function sample(x,y) return check({hp=1,x=x,y=y},b) end
  assert(sample(l,t) and sample(r,base) and not sample(l-.01,t) and not sample(r+.01,t)
         and not sample(l,t-.01) and not sample(r,base+.01))
  box={l,t,r,base}
  return check(a,b)
 end)
 return function(s,w,spec)
  box=nil;controller.finish(s,w,spec,1/60)
  return box
 end
end
