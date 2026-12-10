import assert from 'node:assert/strict';

export function installHereticProjectileCues(scripts, definitions) {
  const moves = definitions.weeklyBosses.find(boss => boss.controller === 'heretic').moves;
  const init = 'MapleInit006', logic = 'MapleLogic012';
  const anchor = 'refs[547]=readTable(refs.packedTable547)';
  const warn = 'if c.t>=t-48 and c.t<t and(i==1 or c.t>=q.spawn_ticks[i-1])then';
  assert.equal(scripts.get(init).split(anchor).length,2);
  assert.equal(scripts.get(logic).split(warn).length,2);
  const lines = [anchor,"for _,boss in ipairs(refs[547]) do if boss.controller=='heretic' then"];
  for (const [key, old, fresh, lead, spawns] of [['WH02',[42],[1],72,[72,108,144]],['WH09',[42,204],[1,169],71,[96,240]]]) {
    const card=moves[key];
    assert.deepEqual([card.locks,card.shotWarningTicks,card.shots[0].spawn_ticks],[fresh,lead,spawns]);
    lines.push('local c=boss.moves.'+key, 'assert(c.shotWarningTicks==nil and #c.locks=='+old.length+
      old.map((t,i)=>' and c.locks['+(i+1)+']=='+t).join('')+')',
      'c.shotWarningTicks='+lead+';c.locks={'+fresh.join(',')+'}');
  }
  lines.push('end end');
  scripts.set(init,scripts.get(init).replace(anchor,()=>lines.join('\n')));
  scripts.set(logic,scripts.get(logic).replace(warn,warn.replace('t-48','t-(c.move.shotWarningTicks or 48)')));
  return [logic,init];
}
