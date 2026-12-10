import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

export function installAndriusSwipe(source){
  const canonical=readFileSync(new URL('../weekly-andrius.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const begin=canonical.indexOf(' local function swipeBounds(');
  const end=canonical.indexOf(' -- Charge path shared',begin);
  assert.ok(begin>=0 && end>begin);
  const prior=source.indexOf(' local function drawSpinZone(');
  const last=source.indexOf(' end\n',source.indexOf('  for x=left+4,right-4,16 do',prior))+5;
  const final=source.indexOf(' end\n',last)+5;
  assert.ok(prior>=0 && last>prior && final>last);
  assert.ok(source.slice(prior,final).endsWith('  end\n end\n'));
  source=source.slice(0,prior)+canonical.slice(begin,end)+source.slice(final);
  for(const [old,next] of [
    ['c.left,c.right=math.min(c.origin+c.dir*20,c.origin+c.dir*176),math.max(c.origin+c.dir*20,c.origin+c.dir*176)','c.left,c.right=swipeBounds(c)'],
    ["if m.kind=='swipe'and t>=60 and t<72 then V(s,w,c.seen[1],c.left,c.right,410,m.damage)","if m.kind=='swipe'and t>=60 and t<72 then V(s,w,c.seen[1],c.left,c.right,swipeTop,m.damage)"],
    ['drawSpinZone(j,c,spec.floorY,s.camera,X)','drawMeleeZone(j,c,spec.floorY,s.camera,X)'],
    ['local aa=({swipe=72,tail=84,leap=120})[m]','local aa=({tail=84,leap=120})[m]']
  ]){
    assert.equal(source.split(old).length,2,old);
    source=source.replace(old,()=>next);
  }
  return source;
}
