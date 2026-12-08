import assert from 'node:assert/strict';

export function showCanopyBattleStatus(source) {
  const newline=source.includes('\r\n') ? '\r\n' : '\n';
  const before=`say('Info','')
say('Timing',section=='art' and timing or '')`;
  const after=`local canopy=not menuOpen and frame.fieldBoss
if canopy and canopy.id=='original-canopy-fungus' then
 say('Info',canopy.name..'　HP '..math.max(0,math.ceil(canopy.hp))..' / '..canopy.maxhp)
else
 canopy=nil
 say('Info','')
end
say('Timing',section=='art' and timing or '')`;
  const notice=`if not menuOpen and frame.storyForest then say('Notice',frame.storyForest.message)`;
  const withCanopy=`if canopy then say('Notice',canopy.label or '')
elseif not menuOpen and frame.storyForest then say('Notice',frame.storyForest.message)`;
  const replace=(input,anchor,insert)=>{
    const match=anchor.replaceAll('\n',newline);
    assert.equal(input.split(match).length,2,'Unexpected canopy HUD anchor: '+anchor);
    return input.replace(match,()=>insert.replaceAll('\n',newline));
  };
  return replace(replace(source,before,after),notice,withCanopy);
}
