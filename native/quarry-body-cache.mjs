import assert from 'node:assert/strict';
import fs from 'node:fs';

function unique(source,from,to){
 assert.equal(source.split(from).length,2,'unexpected native anchor: '+from.slice(0,72));
 return source.replace(from,()=>to);
}
export function installQuarryLogic(source){
 const draw="  C.drawFieldDisplayArt(f,art,x,e.y,height,'rect',quality,flip)";
 const emit=`  if C.nativeQuarryBody and quality=='h48c32' and not f.rectIndex then
   local w=height*art.box[3]/art.box[4]
   local anchor=art.anchorX or .5
   f.draws[#f.draws+1]={kind='quarry_body',profile=art.profiles[quality],
    x=x-(flip and (1-anchor) or anchor)*w,y=e.y-height,w=w,h=height,flip=flip}
  else
`+draw+"\n  end";
 return unique(source,draw,emit);
}
export function installQuarryView(source){
 const renderer=fs.readFileSync(new URL('./quarry-body-cache.lua',import.meta.url),'utf8').trimEnd();
 const raster='local function raster(f,width,height)';
 source=unique(source,raster,renderer+'\n'+raster);
 const sprite="elseif d.kind=='sprite'then\nlocal p=C.assets and C.assets[d.asset]";
 source=unique(source,sprite,"elseif d.kind=='quarry_body'then quarryBody(d,width,height,rect,mark,cells)\n"+sprite);
 const main="frame=C.frame(s,'sprite','h64c32')";
 return unique(source,main,"C.nativeQuarryBody=true\n"+main+"\nC.nativeQuarryBody=nil");
}

