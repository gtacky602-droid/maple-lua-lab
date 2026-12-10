import assert from 'node:assert/strict';

function replace(source,anchor,value) {
 assert.equal(source.split(anchor).length,2,'Expected one '+anchor);
 return source.replace(anchor,()=>value);
}

export function installAzhdahaAbsorptionMotion(source,canonical){
 const start=' local function absorptionPose(c)',end=' local function strikePose(c)';
 assert.equal(canonical.split(start).length,2);assert.equal(canonical.split(end).length,2);
 assert(!source.includes(start));
 const code=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
 const draw=`  local function drawBody(...)
   local body={draws={}}
   C.drawFieldDisplayArt(body,C.azhdahaWeeklyArt.idle,...)`;
 const compact=` local absorptionArt
 local function castArt(art)
  if absorptionArt then return absorptionArt end
  local p=art.profiles.h32c16
  local colors={}
  for _,r in ipairs(p.runs) do
   for y=r[2],r[2]+r[4]-1 do for x=r[1],r[1]+r[3]-1 do colors[y*p.width+x]=r[5] end end
  end
  local width=128
  local height=math.floor(width*p.height/p.width+.5)
  local runs={}
  for y=0,height-1 do
   local sy=math.floor((y+.5)*p.height/height)
   local left,shade=0,nil
   for x=0,width do
    local color=x<width and colors[sy*p.width+math.floor((x+.5)*p.width/width)] or nil
    if color~=shade then
     if shade then runs[#runs+1]={left,y,x-left,1,shade} end
     left,shade=x,color
    end
   end
  end
  absorptionArt={source=art.source,box=art.box,anchorX=art.anchorX,profiles={legacy={width=width,height=height,runs=runs}}}
  return absorptionArt
 end
`;
 const section=`  local function drawBody(x,y,h,mode,profile,flip)
   local body={draws={}}
   local art=C.azhdahaWeeklyArt.idle
   local pose=e.hp>0 and absorptionPose(c)
   if pose then
    if mode~='rect' then art=castArt(art);profile='legacy' end
    C.drawBossPose(body,art,x,y,h,mode,profile,pose,nil,5,flip)
   else C.drawFieldDisplayArt(body,art,x,y,h,mode,profile,flip) end`;
 const view=source.match(/function (\w+)\.observe\(f,s,w,spec,bb,af\)\nlocal c,e=w\.cast,w\.primary/);
 assert(view,'Expected the R459 Azhdaha observer');
 source=replace(source,view[0],compact+code+view[0]);
 return replace(source,'local bodyScale=3.34\n'+draw,'local bodyScale=3.34\n'+section);
}
