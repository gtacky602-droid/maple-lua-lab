import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const name='MapleLogic010';
const replacements=[
 ["local function j(x,y,v,aS,n)\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=v,h=aS,color=n}",
  "local function j(x,y,v,aS,n,tint)\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=v,h=aS,color=n,signoraTint=tint}"],
 ["j(b.lo,b.y-8,b.hi-b.lo,8,'#513b44')",
  "if ah.now and c.id=='WZ06' then b=K(e.x+c.dir*87,44,c.floor,84) end\nif c.id=='WZ07' and not ah.now then j(b.lo,b.y-8,b.hi-b.lo,8,'#513b44') else j(b.lo,b.y-b.h,b.hi-b.lo,b.h,ah.now and '#ff885e' or '#fff0b6',ah.now and .38 or .19) end"],
 ["j(x+aR*211*U/36-21,c.floor-14,42,14,n)","j(x+aR*211*U/36-23,c.floor-48.4,46,48.4,n,.66)"],
 ["j(x+c.dir*155*U/72-23,c.floor-12,46,12,n)","j(x+c.dir*155*U/72-24,c.floor-58,48,58,n,.66)"],
 ["j(x-44,c.floor-8,88,8,n);j(x-23,c.floor-18,46,8,n)",
  "local fire=o.kind=='fire'\nlocal active=not fire or U==1 or U==91\nlocal r,h=fire and 49 or 44,fire and 31 or 32\nj(x-r,c.floor-h,2*r,h,active and n or '#ffe2b7',active and .66 or .18)\nj(x-23,c.floor-12,46,8,active and n or '#ffe2b7')"],
 ["elseif o.kind=='impact'then j(x-60,c.floor-6,120,6,U>=36 and n or'#ffe2b7')",
  "elseif o.kind=='impact'then\nif U==0 then j(o.drawX-20,o.drawY-8,40,14,n)\nelseif U<42 then j(o.x-61,c.floor-90,122,90,U>=36 and n or '#ffe2b7',U>=36 and .66 or .18) end"],
 ["j(x-r,o.y-r/2,2*r,r,n)","j(x-r,o.y-r,2*r,2*r,n,.66)"],
 ["j(x-20,y-13,40,26,n);j(x-12,y-12,22,5,'#e6faff')","j(x-20,y-8,40,14,n);j(x-12,y-7,22,5,'#e6faff')"]
];
export function installAzhdahaGeometry(scripts){
 const src=scripts.get(name);
 assert(typeof src==='string');
 const view=scripts.get('MapleView');
 assert.equal(typeof view,'string','Missing MapleView for the tint contract');
 assert.equal(view.split('d.signoraTint and colorBlender(d.color,d.signoraTint)').length,2,'Expected native tint compositor');
 const marker='modules["weekly-azhdaha"]=function()';
 const begin=src.indexOf(marker),end=src.indexOf('modules["',begin+marker.length);
 assert(begin>=0 && begin===src.lastIndexOf(marker) && end>begin,'Azhdaha module boundary');
 const eol=src.includes('\r\n')?'\r\n':'\n';
 let part=src.slice(begin,end).replaceAll('\r\n','\n');
 for(const guard of ['local pose=e.hp>0 and absorptionPose(c)','K(e.x+c.dir*87,44,c.floor,84)','K(o.x+aR*ap,23,c.floor,48.4)','math.abs(a.x-x)<=29 and y>=a.y-82 and y<=a.y','K(o.x,61,c.floor,90)']){
  assert(part.includes(guard),'Missing Azhdaha contract '+guard);
 }
 for(const [from,to] of replacements){
  assert.equal(part.split(from).length,2,'Expected one Azhdaha anchor '+from);
  part=part.replace(from,()=>to);
 }
 scripts.set(name,src.slice(0,begin)+part.replaceAll('\n',eol)+src.slice(end));
 return [name];
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const [base,out]=process.argv.slice(2);
 assert(base&&out&&path.resolve(base)!==path.resolve(out));
 const scripts=new Map();
 for(const n of [name,'MapleView']) scripts.set(n,await readFile(path.join(base,n+'.lua'),'utf8'));
 installAzhdahaGeometry(scripts);
 assert.throws(()=>installAzhdahaGeometry(scripts),/Azhdaha anchor/);
 await mkdir(out,{recursive:true});await writeFile(path.join(out,name+'.lua'),scripts.get(name));
}
