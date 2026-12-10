import assert from 'node:assert/strict';

const original = {
  XB01: {total:108, recovery:66, locks:[12], windows:[[36,42],[54,60]]},
  XB02: {total:156, recovery:102, locks:[18], windows:[[42,48],[66,72],[90,96]], raiseTell:54},
  XB03: {total:240, recovery:192, locks:[18], windows:[[48,138],[72,162],[96,186]]},
};
function luaNumbers(value) {
  if (Array.isArray(value)) return '{'+value.map(luaNumbers).join(',')+'}';
  assert(Number.isInteger(value));
  return String(value);
}
export function installXbalanqueWarning(scripts, spec) {
  const name='MapleLogic013', source=scripts.get(name);
  const anchor='function D.spawn(s,k,m)\nlocal a=m.arena';
  assert.equal(source.split(anchor).length,2,'Expected R470 Xbalanque spawn anchor');
  const assign=["local moves=m.moves","if moves.XB01.windows[1][1]==36 then"];
  for (const [key,base] of Object.entries(original)) {
    const card=spec.moves[key];
    const shift=card.windows[0][0]-base.windows[0][0];
    assert.equal(shift,({XB01:40,XB02:34,XB03:27})[key]);
    assert.deepEqual(card.windows,base.windows.map(w=>w.map(n=>n+shift)));
    assert.deepEqual(card.locks,base.locks);
    assert.equal(card.recovery,base.recovery+shift);assert.equal(card.total,base.total+shift);
    assign.push('local card=moves.'+key,
      'assert(card.total=='+base.total+' and card.recovery=='+base.recovery+' and card.locks[1]=='+base.locks[0]+')',
      'card.windows='+luaNumbers(card.windows)+';card.total='+card.total+';card.recovery='+card.recovery);
    if ('raiseTell' in base) {
      assert.equal(card.raiseTell,base.raiseTell+shift);
      assign.push('assert(card.raiseTell=='+base.raiseTell+');card.raiseTell='+card.raiseTell);
    }
  }
  const parent=spec.moves.XB07;
  const a=parent.variants.A,b=parent.variants.B;
  assert.deepEqual([a.total,a.recovery,a.children[1].at,b.total,b.recovery,b.children[1].at],[392,284,148,517,409,190]);
  assert.deepEqual([parent.total,parent.recovery],[a.total,a.recovery]);
  assign.push('local parent=moves.XB07;local a,b=parent.variants.A,parent.variants.B',
    'assert(parent.total==318 and a.total==318 and a.children[2].at==108 and b.total==456 and b.children[2].at==156)',
    'parent.windows='+luaNumbers(parent.windows)+';parent.locks='+luaNumbers(parent.locks)+';parent.total='+parent.total+';parent.recovery='+parent.recovery,
    'a.total='+a.total+';a.recovery='+a.recovery+';a.children[2].at='+a.children[1].at,
    'b.total='+b.total+';b.recovery='+b.recovery+';b.children[2].at='+b.children[1].at,
    'else assert(moves.XB01.total==148 and moves.XB02.total==190 and moves.XB03.total==267 and moves.XB07.total==392) end');
  scripts.set(name,source.replace(anchor,()=>['function D.spawn(s,k,m)',...assign,'local a=m.arena'].join('\n')));
  return [name];
}
