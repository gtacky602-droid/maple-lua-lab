import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

export function installRonovaFinale(source){
  const web=readFileSync(new URL('../stygian-ronova-view.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const helper=(start,end)=>web.slice(web.indexOf(' local function '+start+'('),web.indexOf(' local function '+end+'('));
  const floor=helper('verdictFloor','objectives'),hint=helper('verdictHint','hint');
  assert.ok(floor.startsWith(' local function verdictFloor(') && hint.startsWith(' local function verdictHint('));
  const gate="if c.t>=612 and c.t<846 then\nfor x=52,912,23 do\nif not p.gateX or math.abs(p.gateX-x)>.7*r.spec.arena.unit then\nd(x,k-7,7,7,e,.78)\nif c.t>=840 then d(x,k-162,7,155,e,.46,true)end\nend\nend\nend";
  for(const [old,newText] of [
    ["local function ar(r,c,p)\nif r.status=='clear'then return'最後の審問を終えた'end",hint+floor+"local function ar(r,c,p)\nif r.status=='clear'then return'最後の審問を終えた'end"],
    ["if c.t<240 then return'終告 1","if c.t<840 and p.downGeneration~=r.generation then return '今回の裁定は対象外' end\nif c.t<240 then return'終告 1"],
    ["return p.gateX and'終告 3","if c.t>=840 then return verdictHint(p.finalVerdict) end\nreturn p.gateX and'終告 3"],
    ["c.t<612 and 2 or c.t<846 and 3","c.t<612 and 2 or c.t<840 and 3"],
    ["if p.gateX and c.t<846 then","local exempt=p.downGeneration~=r.generation and (c.t<840 or p.finalVerdict=='prior-down')\nif not exempt and p.gateX and c.t<=840 then"],
    ["ab(s,r,c,'verdict-safe',p.found)","if c.key=='RN08' then p.finalVerdict=p.downGeneration~=r.generation and 'prior-down' or 'gate' end\nab(s,r,c,'verdict-safe',p.found)"],
    ["if A.down(s,r,a,'authority_lethal',c)then p.verdict=true end","local standing=a.hp>0\nlocal down=A.down(s,r,a,'authority_lethal',c)\nif down then p.verdict=true end\nif c.key=='RN08' then p.finalVerdict=down and 'down' or standing and 'avoided' or 'prior-down' end"],
    [gate,"if not exempt and c.t>=612 and c.t<=840 then verdictFloor(d,r.spec,p.gateX,c.t) end"]
  ]){
    assert.equal(source.split(old).length,2,old);
    source=source.replace(old,()=>newText);
  }
  return source;
}
