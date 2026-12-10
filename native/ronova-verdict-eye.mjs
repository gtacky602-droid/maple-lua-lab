import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

export function installRonovaVerdictEye(source){
  const moduleStart=source.indexOf('modules["stygian-ronova-view"]=function()');
  const moduleEnd=source.indexOf('\nmodules["',moduleStart+1);
  assert.ok(moduleStart>=0 && moduleEnd>moduleStart);
  let body=source.slice(moduleStart,moduleEnd);
  const web=readFileSync(new URL('../stygian-ronova-view.lua',import.meta.url),'utf8');
  const helper=web.slice(web.indexOf(' local function verdictEye('),web.indexOf(' local function battleCues('));
  assert.ok(helper.startsWith(' local function verdictEye(') && helper.includes('g.top'));
  const entry='local function H(d,r,c,v)';
  const output='v.areas[#v.areas+1]={left=g.left,right=g.right,top=g.top,bottom=g.bottom,active=z.active,judge=z.judge}';
  assert.equal(body.split(entry).length,2);assert.equal(body.split(output).length,2);
  assert.ok(!body.includes('local function verdictEye('));
  body=body.replace(entry,()=>helper+entry).replace(output,()=> 'if z.judge then verdictEye(d,g,c.t,c.data.lock_ticks[1],z.active) end\n'+output);
  for(const [before,after] of [
    ['local function ai(d,x,w,y)','local function ai(d,x,w,y,openInterior)'],
    ['d(x-w+3,y-104,w*2-6,101,safe,.13,true)','if not openInterior then d(x-w+3,y-104,w*2-6,101,safe,.13,true) end'],
    ['ai(d,p.gateX,w,k)','ai(d,p.gateX,w,k,true)'],
  ]){
    assert.equal(body.split(before).length,2);body=body.replace(before,after);
  }
  return source.slice(0,moduleStart)+body+source.slice(moduleEnd);
}
