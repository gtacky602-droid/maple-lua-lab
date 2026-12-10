import assert from 'node:assert/strict';

export function installChildeHazardGeometry(moduleSource,canonical){
 const moduleAnchor='modules["weekly-childe"]=function()';
 const at=moduleSource.indexOf(moduleAnchor);
 assert.equal(moduleSource.split(moduleAnchor).length,2);
 const prefix=moduleSource.slice(0,at);
 let source=moduleSource.slice(at);
 function once(a,b){assert.equal(source.split(a).length,2,a);source=source.replace(a,()=>b);}
 const first=' -- Hit shapes last for one simulation step',wave=' local function wave(s,w,c,index,shape,element)';
 const helpers=canonical.slice(canonical.indexOf(first),canonical.indexOf(wave));
 assert(helpers.startsWith(first) && !source.includes(first));
 once(wave,helpers+wave+'\n  rememberHit(c,shape.lo,shape.y-shape.height,shape.hi,shape.y)');
 const next='    local x=p.x+c.dir*p.speed';
 once(next,next+'\n    rememberHit(c,math.min(p.x,x)-p.radius,p.y-p.radius,math.max(p.x,x)+p.radius,p.y+p.radius)');
 const step='local c=w.cast;c.tick=c.tick+1;local t=c.tick';
 once(step,step+'\n  activeShapes[c]=nil');
 const warn='   for _,warn in ipairs(warnings(c)) do local b=warn.shape';
 once(warn,'   drawHitShapes(f,c,s.camera)\n'+warn);
 const oldFloor="    rect(b.lo,b.y-6,b.hi-b.lo,6,'#352942')\n    rect(b.lo+3,b.y-4,math.max(1,b.hi-b.lo-6),3,warn.active and '#fa8d72' or '#ffe5ac')";
 const warnBlock=canonical.indexOf('    if not warn.active then');
 assert(warnBlock>0);
 once(oldFloor,canonical.slice(warnBlock,canonical.indexOf('    end',warnBlock)+7));
 const begin="   if c.id=='WC01' or c.id=='WC03' then",end='   for _,p in ipairs(c.arrows) do';
 const visualStart='   for index,win in ipairs(c.move.windows) do';
 const obs=canonical.indexOf(' function controller.observe');
 const oldAt=source.indexOf(begin,source.indexOf(' function controller.observe'));
 const a=canonical.indexOf(visualStart,obs);
 assert(oldAt>=0 && a>=0);
 once(source.slice(oldAt,source.indexOf(end,oldAt)),canonical.slice(a,canonical.indexOf(end,a)));
 return prefix+source;
}
