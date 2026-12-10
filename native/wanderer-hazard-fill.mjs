import assert from 'node:assert/strict';
export function installWandererHazardFill(source){
 const old='d(g.left+3,g.top+3,g.right-g.left-6,g.bottom-g.top-6,B,.35,true)';
 assert.equal(source.split(old).length,2);
 return source.replace(old,'d(g.left,g.top,g.right-g.left,g.bottom-g.top,B,.35)');
}
