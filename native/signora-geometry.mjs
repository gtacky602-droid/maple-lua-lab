import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const name='MapleLogic010';
const edits=[
 ["local function ao(c)","local function ao(c,visual)"],
 ["ac[#ac+1]={shape=aK(c,i),at=aN[1],ends=aN[2],active=c.t>=aN[1]}",
  "local shape=aK(c,i)\nif visual and c.id=='WS14' and i<3 and c.t>=aN[1] then shape=aV(c.twister,45,c.floor,111) end\nac[#ac+1]={shape=shape,at=aN[1],ends=aN[2],active=c.t>=aN[1]}"],
 ["local function J(x,y,al,X,S)\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=al,h=X,color=S}",
  "local function J(x,y,al,X,S,opacity)\nf.draws[#f.draws+1]={kind='rect',x=x-s.camera,y=y,w=al,h=X,color=S,signoraTint=opacity}"],
 ["for _,by in ipairs(ao(c))do local b=by.shape\nJ(b.lo,b.y-5,b.hi-b.lo,5,'#51394e')",
  "for _,by in ipairs(ao(c,true))do local b=by.shape\nJ(b.lo,b.y-b.h,b.hi-b.lo,b.h,by.active and '#ff875c' or '#ffe3a8',by.active and .38 or .19)"],
 ["local x,y=p.drawX or p.x,p.drawY or p.y\n    if p.ring then",
  "local x,y=p.drawX or p.x,p.drawY or p.y\n    J(x-p.radius,y-p.radius,2*p.radius,2*p.radius,aA[j],.66)\n    if p.ring then"],
 ["     local heading=age<63 and p.dir or -p.dir\n",""],
 ["     J(x-heading*29-5,y-2,10,4,'#83bbd8')\n",""],
 ["     J(x-dx*22-2,y-dy*22-2,4,4,'#83bbd8')\n",""],
 ["     J(x-17,y-22,34,44,'#773046')\n",""],
 ["     J(x-2*scale,y-4*scale,4*scale,10*scale,'#fff2ad')\n",""],
 ["     J(x-p.radius,y-5,p.radius*2,10,aA[j])\n",""],
 ["local as=math.sin(c.t*.14+i)*26","local as=math.sin(c.t*.14+i)*(c.twister and 7 or 26)"]
];

export function installSignoraGeometry(scripts){
 const original=scripts.get(name);
 assert.equal(typeof original,'string','Missing '+name);
 const begin='modules["weekly-signora"]=function()';
 const at=original.indexOf(begin);
 assert(at>=0 && at===original.lastIndexOf(begin),'Expected one Signora module');
 const next=original.indexOf('modules["',at+begin.length);
 assert(next>at,'Missing packed module boundary');
 const eol=original.includes('\r\n')?'\r\n':'\n';
 let section=original.slice(at,next).replaceAll('\r\n','\n');
 const guard='an=aV(c.twister,45,c.floor,111)\nend\nbp(s,w,spec,c,i,an,c.move.damage,c.element,true)';
 assert.equal(section.split(guard).length,2,'Unexpected authoritative tornado geometry');
 for(const [from,to] of edits){
   assert.equal(section.split(from).length,2,'Expected one exact Signora anchor: '+from);
   section=section.replace(from,()=>to);
 }
 const view=scripts.get('MapleView');
 const from='if d.rotation and d.rotation~=0 then rotatedRect(d) else rect(d.x,d.y,d.w,d.h,d.color) end';
 assert.equal(view.split(from).length,2,'Expected one exact Signora compositor anchor');
 scripts.set('MapleView',view.replace(from,'if d.rotation and d.rotation~=0 then rotatedRect(d) else rect(d.x,d.y,d.w,d.h,d.color,d.signoraTint and colorBlender(d.color,d.signoraTint)) end'));
 scripts.set(name,original.slice(0,at)+section.replaceAll('\n',eol)+original.slice(next));
 return [name,'MapleView'];
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const [base,out]=process.argv.slice(2);
 assert(base&&out&&path.resolve(base)!==path.resolve(out),'Expected distinct readback and overlay');
 const scripts=new Map();
 for(const key of [name,'MapleView']) scripts.set(key,await readFile(path.join(base,key+'.lua'),'utf8'));
 installSignoraGeometry(scripts);
 assert.throws(()=>installSignoraGeometry(scripts),/exact Signora anchor/);
 await mkdir(out,{recursive:true});
 for(const [key,value] of scripts) await writeFile(path.join(out,key+'.lua'),value);
}
