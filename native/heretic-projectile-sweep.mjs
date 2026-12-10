import assert from 'node:assert/strict';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const moduleName='MapleLogic012';
const changes=[
 [`K(s,w,c,p.group,{k(math.min(p.x,nx)-p.w,math.max(p.x,nx)+p.w,
math.max(p.y,ny)+p.h+78,math.abs(p.y-ny)+2*p.h+78,p.color)},`,
  `local sweep=k(math.min(p.x,nx)-p.w,math.max(p.x,nx)+p.w,
math.max(p.y,ny)+p.h,math.abs(p.y-ny)+2*p.h,p.color)
p.sweep=sweep
K(s,w,c,p.group,{k(sweep.lo,sweep.hi,sweep.y+78,sweep.h+78,p.color)},`],
 [`o(p.x-p.w,p.y-p.h,2*p.w,2*p.h,p.color,.82)
P(o,p.x-p.w,p.y-p.h,2*p.w,2*p.h,'#eefcff',.78)`,
  `local sweep=p.sweep
local x,y,width,height=p.x-p.w,p.y-p.h,2*p.w,2*p.h
if sweep then x,y,width,height=sweep.lo,sweep.y-sweep.h,sweep.hi-sweep.lo,sweep.h end
o(x,y,width,height,p.color,.82)
P(o,x,y,width,height,'#eefcff',.78)`]
];

export function installHereticProjectileSweep(scripts){
 let source=scripts.get(moduleName);
 assert.equal(typeof source,'string','Missing packed module '+moduleName);
 for(const [before,after] of changes){
  const forms=['\n','\r\n'].map(eol=>[before.replaceAll('\n',eol),after.replaceAll('\n',eol)]);
  const matches=forms.reduce((n,[from])=>n+source.split(from).length-1,0);
  assert.equal(matches,1,'Expected exactly one Heretic projectile anchor: '+before);
  const [from,to]=forms.find(([from])=>source.includes(from));
  source=source.replace(from,()=>to);
 }
 scripts.set(moduleName,source);
 return [moduleName];
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const [base,out]=process.argv.slice(2);
 assert(base&&out,'Expected full packed readback directory and new overlay directory');
 const filename=moduleName+'.lua';
 assert.notEqual(path.resolve(base),path.resolve(out));
 const scripts=new Map([[moduleName,await readFile(path.join(base,filename),'utf8')]]);
 installHereticProjectileSweep(scripts);
 assert.throws(()=>installHereticProjectileSweep(scripts),/exactly one/);
 await mkdir(out,{recursive:true});
 await writeFile(path.join(out,filename),scripts.get(moduleName));
}
