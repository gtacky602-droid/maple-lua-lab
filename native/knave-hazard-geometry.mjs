import assert from 'node:assert/strict';
export function installKnaveHazardGeometry(source){
 const begin='modules["weekly-knave"]=function()', next='modules["weekly-primal-fire"]=function()';
 const low=source.indexOf(begin),high=source.indexOf(next,low);
 assert(low>=0 && high>low);
 let s=source.slice(low,high);
 function once(a,b){assert.equal(s.split(a).length,2,a);s=s.replace(a,()=>b);}
 once('local function O(x,y,aB,K,ap,W)',"local hazardLayer={}\nlocal function fillHazard(x,y,width,height)\n hazardLayer[#hazardLayer+1]={kind='rect',x=x-s.camera,y=y,w=width,h=height,color='#773447',opacity=.48}\nend\nlocal function O(x,y,aB,K,ap,W)");
 once('end\nreturn m\nend','if #hazardLayer>0 then table.move(f.draws,1,#f.draws,#hazardLayer+1,hazardLayer);f.draws=hazardLayer end\nend\nreturn m\nend');
 const original='O(z.lo,z.y-2,z.hi-z.lo,3,aR,W)\nO(z.lo,z.y-z.height,2,z.height,aR,W);O(z.hi-2,z.y-z.height,2,z.height,aR,W)';
 once(original,'local top,bottom=z.y-z.height,z.y+5\nif c.t>=z.at then fillHazard(z.lo,top,z.hi-z.lo,bottom-top) end\nO(z.lo,bottom-3,z.hi-z.lo,3,aR,W)\nO(z.lo,top,2,bottom-top,aR,W);O(z.hi-2,top,2,bottom-top,aR,W)');
 const shot='O(p.x-17,p.y-7,34,14,dark);O(p.x-11,p.y-10,22,20,aR);O(p.x-4,p.y-4,8,8,aa)';
 once(shot,'local x=p.x-p.dx\nfillHazard(x-.22*U,p.y-22,.44*U,49)\n'+shot.replaceAll('p.x','x'));
 return source.slice(0,low)+s+source.slice(high);
}
