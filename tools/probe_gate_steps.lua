-- Locate the already-installed move controller without replacing any gameplay rule.
return function(C,key)
 local visited={}
 local function find(f)
  if type(f)~='function' or visited[f] then return end
  visited[f]=true
  for index=1,100 do
   local name,v=debug.getupvalue(f,index)
   if not name then break end
   if type(v)=='table' and v.warnings and v.damage and v.inside and v.lock and v.shapes then return v end
   local hit=find(v)
   if hit then return hit end
  end
 end
 local M
 for _,f in pairs(C) do M=find(f); if M then break end end
 assert(M,'missing actual gate move controller')
 local damage=M.damage
 local events={}
 M.damage=function(s,w,spec,c,zones,...)
  if c.key==(key or 'WT01') then
   for _,z in ipairs(zones) do events[#events+1]={z.lo,z.y-z.h,z.hi,z.y+5} end
  end
  return damage(s,w,spec,c,zones,...)
 end
 local function collect()
  local before=events;events={}; return before
 end
 return collect,M
end
