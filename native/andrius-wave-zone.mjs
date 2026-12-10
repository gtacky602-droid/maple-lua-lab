import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
export function installAndriusWave(source){
  const web=readFileSync(new URL('../weekly-andrius.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const from=web.indexOf(' local function capsuleInk('),to=web.indexOf(' local function start(',from);
  const old=source.indexOf(' local function drawChargeZone('),end=source.indexOf('function O.spawn(s,w,spec)',old);
  assert.ok(from>=0 && to>from && old>=0 && end>old);
  const helpers=source.slice(old,end);
  assert.ok(helpers.includes('local a,b=right,right') && helpers.endsWith('   last=nextRow\n  end\n end\n'));
  source=source.slice(0,old)+web.slice(from,to)+source.slice(end);
  const prior="if m=='wave'and c.startX then\nH(j,math.min(c.startX,c.finishX),math.max(c.startX,c.finishX),478,T)\nif c.waveX and not c.waveEnded then\nlocal x=c.waveX;X(j,x-22,462,44,18,T);X(j,x-13,448,26,14,M)\nend";
  for(const [a,b] of [
    ['c.startX=c.origin+c.dir*70;c.finishX=c.startX+c.dir*650','c.startX,c.finishX=wavePath(c)'],
    ['v(s,w,c.seen[1],c.lastWaveX or c.startX,x,spec.floorY-14,18,m.damage)','c.waveFrom=c.lastWaveX or c.startX\nv(s,w,c.seen[1],c.waveFrom,x,spec.floorY-14,18,m.damage)'],
    ["  elseif m=='wave' and c.waveX and not c.waveEnded then\n   for i=0,5 do\n    local height=30-i*4\n    X(layer,c.waveX-c.dir*i*6-3,480-height,7,height,i<2 and M or T)\n   end\n",''],
    [prior,"if m=='wave'then\ndrawWaveZone(j,c,spec.floorY,s.camera,X)"]
  ]){
    assert.equal(source.split(a).length,2,a);source=source.replace(a,()=>b);
  }
  return source;
}
