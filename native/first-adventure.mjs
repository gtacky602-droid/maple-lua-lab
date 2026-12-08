import assert from 'node:assert/strict';

// Apply to the R394 MapleView source before native export.
export function firstAdventure(source) {
  const lineBreak = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    ["if q.id=='mond-border-check'then questChoice=i;break end",
     "if q.id=='amber-join'then questChoice=i;break end"],
    ["s=C.new(8);ctx.owner:EnableUpdate(true);redraw()",
     "s=C.new(8);C.action(s,'story_start');ctx.owner:EnableUpdate(true);redraw()"],
    ['local function bossPractice(wolf)', 'local function practice(kind)'],
    ['  if wolf then', "  if kind=='wolf' then"],
    ["  else\n   s=C.new(8);C.action(s,'campaign');s.campaign.quest='boss';C.action(s,'arena')\n  end",
     "  elseif kind=='midboss' then\n   s=C.new(8);C.action(s,'campaign');s.campaign.quest='boss';C.action(s,'arena')\n  else\n   s=C.new(8)\n  end"],
    ["end\nlisten('BossTrial',function()bossPractice(false)end)\nlisten('WolfTrial',function()bossPractice(true)end)\nlisten('Hunt',function()s=C.new(8);section='skill';pendingBackground=nil;potionUntil=0;potionMessage='';hud.config=false end)",
     " ctx.owner.object:GetChild('Hunt'):GetChild('Label').text=hud.practiceReturn and '本編へ戻る' or '訓練場'\nend\nlisten('BossTrial',function()practice('midboss')end)\nlisten('WolfTrial',function()practice('wolf')end)\nlisten('Hunt',function()practice('training')end)"],
  ];
  for (const [oldText, newText] of edits) {
    const anchor = oldText.replaceAll('\n', lineBreak);
    assert.equal(source.split(anchor).length, 2, 'Unexpected MapleView source: ' + oldText);
    source = source.replace(anchor, newText.replaceAll('\n', lineBreak));
  }
  return source;
}
