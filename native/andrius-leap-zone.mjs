import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

// WA03: fix the landing footprint at tick 18 and outline the real contact box until it ends.
export function installAndriusLeap(source){
  const canonical=readFileSync(new URL('../weekly-andrius.lua',import.meta.url),'utf8').replaceAll('\r\n','\n');
  const moves=JSON.parse(readFileSync(new URL('../content/weekly-boss-spawns.json',import.meta.url),'utf8'))
    .weeklyBosses.find(row=>row.controller==='andrius').moves;
  assert.equal(moves.WA03.lock,18);
  const begin=canonical.indexOf(' local swipeTop=410\n');
  const end=canonical.indexOf(' -- Charge path shared',begin);
  assert.ok(begin>=0 && end>begin);
  const zone=canonical.slice(begin,end);
  assert.ok(zone.includes("elseif kind=='leap' and c.left and t<120 then") && zone.includes(' local leapTop=400\n'));
  const prior=source.indexOf(' local swipeTop=410\n');
  const last=source.indexOf(' end\n',source.indexOf('  for x=left+4,right-4,16 do',prior))+5;
  const final=source.indexOf(' end\n',last)+5;
  assert.ok(prior>=0 && last>prior && final>last);
  assert.ok(source.slice(prior,final).endsWith('  end\n end\n'));
  assert.equal(source.slice(prior,final).split(' local function ').length,2);
  source=source.slice(0,prior)+zone+source.slice(final);
  const lock='  spec.moves.WA03.lock='+moves.WA03.lock+'\n';
  assert.ok(!source.includes('spec.moves.WA03.lock'));
  for(const [old,next] of [
    ['  spec.moves.WA04.lock=24\n',lock+'  spec.moves.WA04.lock=24\n'],
    ["elseif m.kind=='leap'and t>=108 and t<120 then V(s,w,c.seen[1],c.left,c.right,400,m.damage)","elseif m.kind=='leap'and t>=108 and t<120 then V(s,w,c.seen[1],c.left,c.right,leapTop,m.damage)"],
    ['local aa=({tail=84,leap=120})[m]','local aa=({tail=84})[m]']
  ]){
    assert.equal(source.split(old).length,2,old);
    source=source.replace(old,()=>next);
  }
  return source;
}
