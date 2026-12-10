import assert from 'node:assert/strict';
import fs from 'node:fs';

export function installRerirMeleeMarks(source){
  const start=source.indexOf('modules["stygian-rerir-view"]=function()');
  const end=source.indexOf('\nmodules["',start+1);
  assert.ok(start>=0 && end>start);
  let body=source.slice(start,end);
  const web=fs.readFileSync(new URL('../stygian-rerir-view.lua',import.meta.url),'utf8');
  const helper=web.slice(web.indexOf(' local function meleeMark('),web.indexOf(' local function hint('));
  assert.ok(helper.startsWith(' local function meleeMark(') && helper.includes('bar(width-6'));
  for(const [from,to] of [
    ['local function af(f,aA)',helper+'local function af(f,aA)'],
    ['local sy=b.y-(ar and 28 or 59)','if ar then return end\nlocal sy=b.y-59'],
    ["if not m.active and (c.key=='RR01' or c.key=='RR06' or c.key=='RR10') then",
     "if c.key=='RR01' or c.key=='RR02' or (not m.active and (c.key=='RR06' or c.key=='RR10')) then"],
    ["if e and l.status=='fighting'then Z(d,s,c,e)end","meleeMark(d,c,A.areas)\nif e and l.status=='fighting'then Z(d,s,c,e)end"],
  ]){
    assert.equal(body.split(from).length,2);body=body.replace(from,()=>to);
  }
  return source.slice(0,start)+body+source.slice(end);
}
