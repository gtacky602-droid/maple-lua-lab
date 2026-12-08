import assert from 'node:assert/strict';

function replaceAnchors(source, edits) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  for (const [before, after] of edits) {
    const anchor = before.replaceAll('\n', newline);
    assert.equal(source.split(anchor).length, 2, 'Unexpected native Lua: ' + before);
    source = source.replace(anchor, after.replaceAll('\n', newline));
  }
  return source;
}

// Apply the shared progression behavior to the packed progression module.
export function capNativeProgression(source) {
  return replaceAnchors(source, [
    ["function C.grantExp(s,b,r,G)", `function C.setContentLevelCap(s,limit)
h(s)
local p=s.progression
if not p or type(limit)~='number' or limit%1~=0 or limit<p.level or limit>B then return false end
p.contentCap=limit
if p.level==limit then p.overflowXp=p.overflowXp+p.xp;p.xp=0 end
return true
end
function C.grantExp(s,b,r,G)`],
    ["while p.level<B and p.xp>=C.expNeeded(p.level)do",
     "local activeCap=p.contentCap or B\nwhile p.level<activeCap and p.xp>=C.expNeeded(p.level)do"],
    ["if p.level==B then p.overflowXp=p.overflowXp+p.xp;p.xp=0 end",
     "if p.level==activeCap then p.overflowXp=p.overflowXp+p.xp;p.xp=0 end"],
    ["f.progression=s.progression;f.nextExp=C.expNeeded(s.progression.level);f.levelCap=B;f.regionEligibility={}",
     `local p=s.progression
f.progression=p;f.levelCap=p.contentCap or B
f.nextExp=p.level<f.levelCap and C.expNeeded(p.level) or 0
f.regionEligibility={}`],
    ["if not n.curve then\nlocal o=100+20*(p.level-1)^2",
     "if n.contentCap then C.setContentLevelCap(s,n.contentCap) end\nif not n.curve then\nlocal o=100+20*(p.level-1)^2"],
  ]);
}

export function startNativeBeta(source) {
  return replaceAnchors(source, [
    ["s=C.new(8);C.action(s,'story_start');ctx.owner:EnableUpdate(true);redraw()",
     "s=C.new(8);C.action(s,'story_start');C.setContentLevelCap(s,80);ctx.owner:EnableUpdate(true);redraw()"],
    ["local nextXp=p and p.level<200 and C.expNeeded(p.level) or 0\n local fraction=nextXp>0 and p.xp/nextXp or (p and p.level>=200 and 1 or 0)",
     "local nextXp=frame.nextExp or 0\n local capped=p and frame.levelCap and p.level>=frame.levelCap\n local fraction=nextXp>0 and p.xp/nextXp or (capped and 1 or 0)"],
    ["write('PlayerHUD','ExpText',p and string.format('EXP   %.2f%%',100*fraction) or '訓練場   ·   EXP 対象外')",
     "write('PlayerHUD','ExpText',p and (capped and 'EXP   MAX' or string.format('EXP   %.2f%%',100*fraction)) or '訓練場   ·   EXP 対象外')"],
  ]);
}
