import assert from 'node:assert/strict';

export function installDvalinGiantOrbMotion(source,canonical){
 const start=' local function giantOrbPose(t)',end=' function dragon.observe(f,s,w,spec,mode,profile)';
 const observe=' function z.observe(f,s,w,spec,W,v)';
 const body='  else C.drawDvalinWeeklyArt(l,ae,af,aT,bodyH,W,v,flip) end';
 for(const [s,a] of [[source,observe],[source,body],[canonical,start],[canonical,end]])assert.equal(s.split(a).length,2,'Expected one '+a);
 assert(!source.includes(start));
 const grid=` local giantOrbArt
 local function chargeArt(art)
  if giantOrbArt then return giantOrbArt end
  local src=art.profiles.h32c16
  local width=116
  local height=math.floor(width*src.height/src.width+.5)
  local function edge(pos,out,base) return math.floor(pos*out/base+.5) end
  local runs={}
  for _,r in ipairs(src.runs) do
   local x,y=edge(r[1],width,src.width),edge(r[2],height,src.height)
   local right,bottom=edge(r[1]+r[3],width,src.width),edge(r[2]+r[4],height,src.height)
   if right>x and bottom>y then runs[#runs+1]={x,y,right-x,bottom-y,r[5]} end
  end
  giantOrbArt={source=art.source,anchorX=art.anchorX,box=art.box,profiles={legacy={width=width,height=height,runs=runs}}}
  return giantOrbArt
 end
`;
 const pose=canonical.slice(canonical.indexOf(start),canonical.indexOf(end));
 return source.replace(observe,()=>grid+pose+observe).replace(body,()=>`  elseif c and c.move.kind=='giant' then
   local art=C.dvalinWeeklyArt[aT]
   if W~='rect' then art=chargeArt(art) end
   C.drawBossPose(l,art,ae,af,bodyH,W,W=='rect' and v or 'legacy',giantOrbPose(c.tick),nil,5,flip)
${body}`);
}
