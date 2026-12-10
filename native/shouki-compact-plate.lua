-- Cache the rotated part on its small pixel grid before scaling it to the screen.
-- Sample about the socket center for both the single- and double-arm poses.
 local compactArmAngles={}
 local function drawCompactGiantPlate(frame,part,x,y,width,angle,both)
  if width<.25 then return end
  local turn=2*math.pi
  local direction=math.floor(angle/turn*64+.5)%64
  local slots=compactArmAngles[part]
  local p=part.profiles.h48c32
  if not slots then
   slots={};compactArmAngles[part]=slots
   local plane={}
   for _,r in ipairs(p.runs) do
    for iy=r[2],r[2]+r[4]-1 do
     for ix=r[1],r[1]+r[3]-1 do plane[iy*p.width+ix]=r[5] end
    end
   end
   slots.plane=plane
  end
  local base=both and 20 or 24
  local key=direction+(both and 64 or 0)
  local tile=slots[key]
  if not tile then
   local co,si=math.cos(direction*turn/64),math.sin(direction*turn/64)
   local plane=slots.plane
   local h=base*part.box[4]/part.box[3]
   local rx=math.ceil((math.abs(co)*base+math.abs(si)*h)/2)
   local ry=math.ceil((math.abs(si)*base+math.abs(co)*h)/2)
   tile={};slots[key]=tile
   for iy=-ry,ry-1 do
    local start,shade=-rx,nil
    for ix=-rx,rx do
     local u=.5+(co*(ix+.5)+si*(iy+.5))/base
     local v=.5+(-si*(ix+.5)+co*(iy+.5))/h
     local color=ix<rx and u>=0 and u<1 and v>=0 and v<1 and
      plane[math.floor(v*p.height)*p.width+math.floor(u*p.width)] or nil
     if shade~=color then
      if shade then tile[#tile+1]={start,iy,ix-start,shade} end
      start,shade=ix,color
     end
    end
   end
  end
  local grid=width/base
  for _,r in ipairs(tile) do
   frame.draws[#frame.draws+1]={kind='rect',x=x+r[1]*grid,y=y+r[2]*grid,w=r[3]*grid,h=grid,color=r[4]}
  end
 end
