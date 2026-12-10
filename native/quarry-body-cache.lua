-- Only the latest full-width placement is retained. Lower widths draw directly.
-- Rect projection intentionally shares the original arithmetic, including the 0.05 expansion.
local quarrySlots={}
local function quarryBody(d,width,height,rect,mark,cells)
 local p=d.profile
 local slot=quarrySlots[width]
 local repeated=slot and slot.x==d.x and slot.y==d.y and slot.flip==d.flip and slot.profile==p and slot.w==d.w and slot.h==d.h and slot.height==height
 if repeated and slot.rows then
  for _,row in ipairs(slot.rows) do
   mark(row.y,row.left,row.right)
   table.move(row,1,row.right-row.left,row.y*width+row.left,cells)
  end
  return
 end
 if not repeated and width==640 then
  slot={x=d.x,y=d.y,flip=d.flip,profile=p,w=d.w,h=d.h,height=height}
  quarrySlots[width]=slot
 end
 local occupied=repeated and {} or nil
 for _,r in ipairs(p.runs) do
  local col=d.flip and p.width-r[1]-r[3] or r[1]
  local x=d.x+col*d.w/p.width
  local y=d.y+r[2]*d.h/p.height
  local w=r[3]*d.w/p.width+.05
  local h=r[4]*d.h/p.height+.05
  rect(x,y,w,h,r[5])
  if occupied then
   local l=math.max(0,math.floor(x*width/960+.5))
   local t=math.max(0,math.floor(y*height/540+.5))
   local rr=math.min(width,math.floor((x+w)*width/960+.5))
   local bb=math.min(height,math.floor((y+h)*height/540+.5))
   if l<rr then
    for j=t,bb-1 do
     local row=occupied[j] or {};occupied[j]=row
     for k=l,rr-1 do row[k]=r[5] end
    end
   end
  end
 end
 if occupied then
  slot.rows={}
  local x0=math.max(0,math.floor(d.x*width/960+.5))
  local x1=math.min(width,math.floor((d.x+d.w+.05)*width/960+.5))
  for j,row in pairs(occupied) do
   local k=x0
   while k<x1 do
    if row[k] then
     local out={y=j,left=k}
     while k<x1 and row[k] do out[#out+1]=row[k];k=k+1 end
     out.right=k;slot.rows[#slot.rows+1]=out
    else k=k+1 end
   end
  end
 end
end
