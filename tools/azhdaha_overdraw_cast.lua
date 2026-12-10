-- Cache an opaque base per native pose, then patch from the real composite.
-- All coordinates in the returned tuples are native 960 x 540 world units.
return function(ctx)
 local width,height,scale=192,108,5
 local cache={}
 local function visibleKey(f)
  local b=f.weeklyBoss
  if not b or b.moveslot~='WZ11.cryo' then return end
  local body,idx
  for i,d in ipairs(f.draws) do
   if d.source=='azhdaha-idle-source-v1.png' then
    if body then return end
    body,idx=d,i
   end
  end
  if not body or body.rotation and body.rotation~=0 then return end
  return table.concat({body.x,body.y,body.w,body.h,tostring(body.flip)},'/'),idx
 end
 local function sharp(viewW,viewH)
  -- At these device scales expanding a rectangle by 0.25 units does not
  -- change the set of sampled pixel centres, including the outer silhouette.
  return viewW==960 and viewH==540 or viewW==1280 and viewH==720 or viewW==1920 and viewH==1080 or viewW==1600 and viewH==900
 end
 local function install(key,base)
  if cache[key] then return end
  local pixels={}
  for _,r in ipairs(base) do
   for y=r[2]/scale,(r[2]+r[4])/scale-1 do
    for x=r[1]/scale,(r[1]+r[3])/scale-1 do pixels[y*width+x]=r[5] end
   end
  end
  cache[key]={runs=base,pixels=pixels}
 end
 local function train(s,f,phase)
  local key,idx=visibleKey(f)
  if not key then return end
  local id=phase and key..':'..math.floor(f.weeklyBoss.moveTick/48) or key
  if not cache[id] then
   local runs=ctx.select(s,f,{idx},true,width)
   local ref=phase and ctx.raster(f,width,height) or nil
   install(id,ctx.compileBase(runs,ref))
  end
 end
 local function patch(base,cells)
  local result={table.unpack(base.runs)}
  local previous={}
  for y=0,height-1 do
   local current={}
   local x=0
   while x<width do
    local pos=y*width+x
    local color,under=cells[pos],base.pixels[pos]
    if color==under then x=x+1
    else
     if under and (not color or #color==9 and color:sub(-2)~='ff') then return nil,'alpha' end
     local left=x
     repeat
      x=x+1;pos=pos+1
     until x==width or cells[pos]~=color or base.pixels[pos]==color or
           (base.pixels[pos] and #color==9 and color:sub(-2)~='ff')
     local column=left*(width+1)+x
     local above=previous[column]
     if above and above[5]==color then above[4]=above[4]+scale
     else
      above={left*scale,y*scale,(x-left)*scale,scale,color}
      result[#result+1]=above
     end
     current[column]=above
    end
   end
   previous=current
  end
  return result
 end
 local function candidate(f,viewW,viewH,limit,existingCells)
  if not sharp(viewW,viewH) then return nil,'viewport' end
  local key=visibleKey(f)
  if not key then return nil,'attack' end
  local base=cache[key]
  if not base then return nil,'pose' end
  local cells=existingCells
  if not cells then
   ctx.cellsOnly=true
   ctx.raster(f,width,height)
   ctx.cellsOnly=false
   cells=ctx.rawCells
  end
  local first,reason=patch(base,cells)
  if first and #first<=limit then return first,'base',cells,#first end
  local phase=cache[key..':'..math.floor(f.weeklyBoss.moveTick/48)]
  local second,note
  if phase then second,note=patch(phase,cells) end
  if second and #second<=limit then return second,'phase',cells,#second end
  local needed=math.min(first and #first or math.huge,second and #second or math.huge)
  if needed==math.huge then return nil,reason or note,cells end
  return nil,'capacity',cells,needed
 end
 -- Preserve an already higher-resolution native result; also keep the original
 -- array on every rejection so the native sparse painter receives the same data.
 local function selectBest(f,viewW,viewH,limit,nativeRuns,nativeWidth)
  if nativeWidth>=width then return nativeRuns,nativeWidth,'native-wide' end
  local nextRuns,reason=candidate(f,viewW,viewH,limit)
  if nextRuns then return nextRuns,width,reason end
  return nativeRuns,nativeWidth,reason
 end
 return train,candidate,cache,visibleKey,install,selectBest
end
