import assert from 'node:assert/strict';

export function installPrimalFourOrbWings(source,canonical,{compact=true}={}){
 const start=' -- WG01\'s four violet orbs',end=' local function wings(rect';
 const helper=canonical.slice(canonical.indexOf(start),canonical.indexOf(end,canonical.indexOf(start)));
 assert(helper.startsWith(start) && helper.includes('local function fourOrbWing(c,side)'));
 function once(from,to){
  assert.equal(source.split(from).length,2,'Expected one '+from);
  source=source.replace(from,()=>to);
 }
 assert(!source.includes(start));
 once(' local function wings(rect,art,x,y,h,tick,lift,opacity,camera)',helper+' local function wings(rect,art,x,y,h,tick,lift,opacity,camera,c)');
 once('   local sy=h/117','   local spread,bank=0,0\n   if c and c.key==\'WG01\' then spread,bank=fourOrbWing(c,side) end\n   local sy=h/117');
 once('+32+math.floor(6*(1+flap)))','+32+math.floor(6*(1+flap)+spread))');
 once('    local py=top+math.floor(v*sy)','    local py=top+math.floor(v*sy-bank*(u+w/2)/57)');
 once('ab,w.clock,bc,wingOpacity,s.camera)','ab,w.clock,bc,wingOpacity,s.camera,c)');
 if(!compact) return source;
 const body='C.drawFieldDisplayArt(aV,wingArt,e.x-s.camera,e.y,ab,bQ,bd,false,nil,nil,wingOpacity)';
 once(body,body+`
if c and c.key=='WG01' and bQ~='rect' then
 local d=aV.draws[#aV.draws]
 C.nativeWeeklyPoseTiles[d]=orbBody(wingArt)
end`);
 const grid=` local orbArt
 local function orbBody(art)
  if orbArt then return orbArt end
  local src=art.profiles.h32c16
  orbArt={profiles={legacy=src}}
  return orbArt
 end
`;
 once(helper,grid+helper);
 return source;
}
