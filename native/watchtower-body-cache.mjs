import assert from 'node:assert/strict';

function replaceOnce(source,from,to){
 assert.equal(source.split(from).length,2,'missing or duplicate exact chapter-body anchor');
 return source.replace(from,()=>to);
}

export function installWatchtowerBody(source){
 const begin="  if C.nativeQuarryBody and quality=='h48c32' and not f.rectIndex then";
 const finish="  C.drawFieldDisplayArt(f,art,x,e.y,height,'rect',quality,flip)\n  end";
 const i=source.indexOf(begin),j=source.indexOf(finish,i);
 assert(i>=0 && j>i);
 const existing=source.slice(i,j+finish.length);
 assert(existing.includes("kind='quarry_body',profile=art.profiles[quality]"));
 const helper=" local function drawCachedChapterBody(f,art,x,y,height,quality,flip)\n"+existing.replaceAll('e.y','y')+"\n end\n";
 source=replaceOnce(source,existing,'  drawCachedChapterBody(f,art,x,e.y,height,quality,flip)');
 const anchor=" local function drawWatchtowerSheet(f,s,e,profile)";
 source=replaceOnce(source,anchor,helper+anchor);
 return replaceOnce(source,"  C.drawFieldDisplayArt(f,body,center,e.y,body.box[4],'rect',quality,flipped)",
  '  drawCachedChapterBody(f,body,center,e.y,body.box[4],quality,flipped)');
}
