import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

function replaceOnce(source, anchor, replacement) {
  assert.equal(source.split(anchor).length,2,'Rerir frontal anchor must occur exactly once');
  return source.replace(anchor,()=>replacement);
}

export function installRerirFrontalWarnings(source) {
  const manifest=JSON.parse(readFileSync(new URL('../docs/stygian-motion-v1/MANIFEST.json',import.meta.url)));
  const cards=manifest.entries.filter(card=>card.boss==='rerir'&&['RR01','RR06'].includes(card.id));
  assert.equal(cards.length,2);
  const anchor='local ag=g.spec.cards[O]\nlocal d=u and ag.variants[u] or ag\ng.serial=g.serial+1';
  const overrides=cards.map(card=>{
    const prior=card.id==='RR01'?[228,18,42]:[198,24,54];
    const shift=card.active_windows[0][0]-prior[2];
    assert.equal(card.total_ticks,prior[0]+shift);
    assert.deepEqual(card.lock_ticks,[prior[1]]);
    return `if O=='${card.id}' then
assert(d.total_ticks==${prior[0]} and d.lock_ticks[1]==${prior[1]} and d.active_windows[1][1]==${prior[2]})
local card={};for field,value in pairs(d) do card[field]=value end
card.active_windows={}
for i,w in ipairs(d.active_windows) do card.active_windows[i]={w[1]+${shift},w[2]+${shift},w[3]} end
card.total_ticks=d.total_ticks+${shift}
card.recovery={d.recovery[1]+${shift},d.recovery[2]+${shift}}
d=card
end`;
  });
  source=replaceOnce(source,anchor,anchor.replace('g.serial=g.serial+1',overrides.join('\n')+'\ng.serial=g.serial+1'));
  source=replaceOnce(source,"c.key=='RR01'and w.sequence>3 then return 96","c.key=='RR01'and w.sequence>3 then return c.windows[4].first-18");
  source=replaceOnce(source,"c.key=='RR01'and c.t>=96","c.key=='RR01'and c.t>=c.windows[4].first-18");
  const paint='G.drawShape(d,z,m.active and F or j,m.active,true)';
  const outline=[
    'local draw=d',
    "if not m.active and (c.key=='RR01' or c.key=='RR06' or c.key=='RR10') then",
    'draw=function(x,y,w,h,col,opacity,fill) if not fill then d(x,y,w,h,col,opacity) end end',
    'end',
    'G.drawShape(draw,z,m.active and F or j,m.active,true)'
  ].join('\n');
  source=replaceOnce(source,paint,outline);
  const web=readFileSync(new URL('../stygian-rerir-moves.lua',import.meta.url),'utf8');
  const start=web.match(/if c\.key=='RR10' then return (\d+) end/g);
  assert.equal(start?.length,1);
  return replaceOnce(source,"if c.key=='RR10'then return 108 end",start[0]);
}
