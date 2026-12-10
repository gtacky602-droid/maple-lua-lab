import assert from 'node:assert/strict';
import fs from 'node:fs';
const lab=fs.readFileSync(new URL('../stygian-beidou.lua',import.meta.url),'utf8').replaceAll('\r','');
function exact(s,a,b){assert.equal(s.split(a).length,2,a);return s.replace(a,()=>b);}
export function installBeidouDuelCues(source){
 const start='modules["stygian-beidou"]=function()',end='modules["stygian-capitano-moves"]=function()';
 const at=source.indexOf(start),stop=source.indexOf(end,at);
 assert(at>=0&&stop>at);
 let body=source.slice(at,stop);
 const times=lab.match(/ local extraTell=\{[^\n]+\}/)[0].trim();
 body=exact(body,'local function g(s,d,c,key,al,x,S)',times+'\nlocal function g(s,d,c,key,al,x,S)');
 body=exact(body,"F(b,'tell',al)","F(b,'tell',al+extraTell[key])");
 const hint="if b.phase=='tell'and b.move.key=='sweep'then";
 const hints=lab.split('\n').filter(line=>line.includes("b.phase=='tell' and b.move.key==")&&line.includes('赤い枠')).map(line=>line.trim().replace("then hint=","then Y="));
 assert.equal(hints.length,2);
 body=exact(body,hint,hints.join('\n')+'\n'+hint);
 const paint=lab.slice(lab.indexOf(' local function paintArea('),lab.indexOf(' local function sword(')).trimEnd();
 body=exact(body,'local function aB(v,x,y,aP,aC,aD,aI)',paint+'\nlocal function aB(v,x,y,aP,aC,aD,aI)');
 const join='table.move(f.draws,1,#f.draws,#Z.draws+1,Z.draws);f.draws=Z.draws';
 body=exact(body,join+'\nv=ai(f,s)\n','');
 const before=["local aj=k.hi-k.lo","local aL=n=='feint'and'#b298be'or(n=='strike'and violet or aO)","P(v,k.lo,k.ground-k.height,aj,k.height,aL)","local ab=n=='strike'and b.tick>=c.timing.impactStart and b.tick<c.timing.impactEnd","v(k.lo,k.ground-k.height,aj,k.height,aL,ab and .39 or .10)","for x=k.lo+4,k.hi-3,18 do","v(x,k.ground-8,6,4,aL)","if ab then v(x,k.ground-k.height+6+(math.floor(x)%19),12,4,'#f0ddff',.8)end","end","end","f.commands=#f.draws"].join('\n');
 body=exact(body,before,'paintArea(v,P,k,n,b.tick,c.timing,aO,violet)\nend\n'+join+'\nf.commands=#f.draws');
 return source.slice(0,at)+body+source.slice(stop);
}
