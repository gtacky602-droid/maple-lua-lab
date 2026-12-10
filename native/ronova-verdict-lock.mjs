import assert from 'node:assert/strict';

function replaceOnce(source, anchor, replacement) {
  assert.equal(source.split(anchor).length, 2, 'Expected one Ronova Lua anchor: '+anchor);
  return source.replace(anchor, () => replacement);
}

export function installRonovaVerdictLock(source, lockTick) {
  assert.equal(typeof source,'string');
  assert.ok(Number.isInteger(lockTick) && lockTick>0 && lockTick<84);
  const begin='function M.begin(s,r,o)\nr.serial=r.serial+1\nlocal d=r.spec.cards[o]';
  const metadata=[
    "if o=='RN05' then",
    '  assert(#d.lock_ticks==1 and d.lock_ticks[1]==84 and d.active_windows[1][1]==132)',
    '  local card={}',
    '  for key,value in pairs(d) do card[key]=value end',
    '  card.lock_ticks={'+lockTick+'}',
    '  d=card',
    'end'
  ].join('\n');
  source=replaceOnce(source,begin,begin+'\n'+metadata);
  const hint="if c.key=='RN05'then return c.t<84 and";
  source=replaceOnce(source,hint,"if c.key=='RN05'then return c.t<c.data.lock_ticks[1] and");
  return replaceOnce(source,'if z.judge and c.t>=84 then','if z.judge and c.t>=c.data.lock_ticks[1] then');
}
