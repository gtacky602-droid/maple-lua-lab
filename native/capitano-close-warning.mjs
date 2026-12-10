import assert from 'node:assert/strict';

// Apply the approved source-card clocks as a local copy; other casts keep their exact data.
export function installCapitanoCloseWarning(source, matches) {
  const cards = matches.matches.capitano.moves;
  const baseline = {CP01: [36, 12, 126, 72], CP02: [51, 24, 204, 129]};
  const clauses = [];
  for (const [id, [first, lock, total, recovery]] of Object.entries(baseline)) {
    const card = cards[id];
    const offset = card.windows[0][0] - first;
    assert.equal(card.windows[0][0], 75);
    assert.deepEqual([card.lock, card.total, card.recovery], [lock,total+offset,recovery+offset]);
    const windows = '{'+card.windows.map(([a,b])=>'{'+a+','+b+'}').join(',')+'}';
    clauses.push([
      (clauses.length ? 'elseif' : 'if')+" key=='"+id+"' then",
      'assert(ax.lock=='+lock+' and ax.windows[1][1]=='+first+' and ax.total=='+total+' and ax.recovery=='+recovery+')',
      'local card={};for k,v in pairs(ax) do card[k]=v end',
      'card.windows='+windows+';card.total='+card.total+';card.recovery='+card.recovery,
      ...(id==='CP02'?['card.lateTell='+card.lateTell]:[]),
      'ax=card',
    ].join('\n'));
  }
  const before='local ax=k.moves[key]\nlocal W=g.target or s.actors[s.active]';
  assert.equal(source.split(before).length,2,'Missing or duplicate R465 Capitano start-cast anchor');
  return source.replace(before,()=>['local ax=k.moves[key]',...clauses,'end','local W=g.target or s.actors[s.active]'].join('\n'));
}
