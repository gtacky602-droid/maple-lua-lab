-- Reuse the actual sparse native assignment, with a counter in place of each UI setter.
-- Foreground control index determines draw order, including for overlapping rectangles.
ctx.makePainter=function()
 local active,positions,old,controls={},{},{},{}
 local writes
 local methods={
  SetVisible=function() writes=writes+1 end,
  SetSizeDelta=function() writes=writes+1 end,
  SetAnchoredPosition=function() writes=writes+1 end
 }
 local proxy=setmetatable({}, {__index=methods,__newindex=function() writes=writes+1 end})
 for i=1,5504 do controls[i]=proxy end
 return function(runs)
  orderedActive,orderedPositions,oldPixels,pool,oldCount=active,positions,old,controls,0
  writes=0
  paintOrdered(runs,5504)
  active,positions=orderedActive,orderedPositions
  local nextBox=1
  for slot=1,5504 do
   if active[slot] then
    local a,b=old[slot],runs[nextBox]
    assert(b,'extra active foreground slot')
    if a~=b then
     for i=1,5 do assert(a[i]==b[i],'z-order changed at '..slot) end
    end
    nextBox=nextBox+1
   end
  end
  assert(nextBox==#runs+1)
  return writes
 end
end
