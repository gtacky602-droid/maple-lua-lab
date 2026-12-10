import assert from 'node:assert/strict';

function replace(source,before,after){
 assert.equal(source.split(before).length,2,'Expected one '+before);
 return source.replace(before,()=>after);
}

// R452 exposes lazy per-profile grids. Keep this replacement internal to WD03.
// Source pixels near alpha, the left neck/face and outer edge remain fixed.
const cleanBreath=`local breathGrids={}
 local function breathProfile(p)
  if breathGrids[p] then return breathGrids[p] end
  local w,h=p.width,p.height
  local color={}
  for _,r in ipairs(p.runs) do
   for y=r[2],r[2]+r[4]-1 do for x=r[1],r[1]+r[3]-1 do color[y*w+x]=r[5] end end
  end
  for pass=1,2 do
   local cleaned={}
   for y=0,h-1 do
   for x=0,w-1 do
    local i=y*w+x
    local c=color[i]
    if c and x>0 and y>0 and x<w-1 and y<h-1 and
     not (x<w*.30 and y>h*.24 and y<h*.67) and
     color[i-1] and color[i+1] and color[i-w] and color[i+w] then
     local score={[c]=1}
     local winner,most=c,1
     for oy=-1,1 do for ox=-1,1 do
      local n=color[i+oy*w+ox]
      if n then score[n]=(score[n] or 0)+1
       if score[n]>most then winner,most=n,score[n] end
      end
     end end
     if most>=4 then c=winner end
    end
    cleaned[i]=c
   end
  end
   color=cleaned
  end
  local runs={}
  for y=0,h-1 do
   local x=0
   while x<w do
    local c=color[y*w+x]
    local rx=x+1
    while rx<w and color[y*w+rx]==c do rx=rx+1 end
    if c then runs[#runs+1]={x,y,rx-x,1,c} end
    x=rx
   end
  end
  local grid={width=w,height=h,runs=runs}
  breathGrids[p]=grid
  return grid
 end
 `;

export function installWeeklyMotionTierArt(source) {
 const anchor=' C.nativeWeeklyPoseTiles=setmetatable';
 assert(!source.includes('C.weeklyMotionGrid='));
 source=replace(source,anchor,' '+cleanBreath+`local variants={}
 C.weeklyMotionGrid=function(art)
  local p=art.profiles.h32c16
  if not p then return end
  if art==C.dvalinWeeklyArt['breath-body'] or art==C.dvalinWeeklyArt.claw then return breathProfile(p) end
  return p
 end
 local function motionArt(art,grid)
  if not variants[art] then variants[art]={source=art.source,box=art.box,anchorX=art.anchorX,profiles={weeklyMotion=grid}} end
  return variants[art]
 end
`+anchor);
 const before="if mode~='rect' and not art.profiles[profile] then profile=";
 source=replace(source,before,`if mode~='rect' and ((art.source and art.source:find('andrius%-weekly')) or art==C.dvalinWeeklyArt['breath-body']) then
    local grid=C.weeklyMotionGrid(art)
    if grid then
     profile='weeklyMotion'
     art=motionArt(art,grid)
    end
   end
   `+before);
 return source;
}

export function installWeeklyMotionTierView(source) {
 const before='if obj then local p=animated(obj,obj.profiles.h64c32 or obj.profiles.h48c32 or obj.profiles.h32c16 or obj.profiles.legacy)';
 assert(!source.includes('local weeklyMotion=f.weeklyBoss'));
 return replace(source,before,before+`
local weeklyMotion=f.weeklyBoss and f.weeklyBoss.move
if C.nativeWeeklyPoseTiles[d] and obj.profiles.weeklyMotion then p=obj.profiles.weeklyMotion
elseif weeklyMotion=='WD03' and obj.source=='dvalin-weekly-parts-source-v1.png' then
 local claw=C.dvalinWeeklyArt.claw
 if cropKey(obj.box)==cropKey(claw.box) then p=C.weeklyMotionGrid(claw) or p else p=obj.profiles.h32c16 or p end
elseif weeklyMotion=='WD03' and obj==C.dvalinWeeklyArt['breath-body'] then p=C.weeklyMotionGrid(obj) or p
elseif weeklyMotion=='WA10' and obj.source and obj.source:find('andrius%-weekly') then p=obj.profiles.h32c16 or p end`);
}
