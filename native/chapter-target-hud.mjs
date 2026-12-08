import assert from 'node:assert/strict';

export function showChapterTargetStatus(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const anchor = [
    " canopy=nil",
    " say('Info','')",
    'end',
    "say('Timing',section=='art' and timing or '')",
  ].join(newline);
  assert.equal(source.split(anchor).length, 2, 'Unexpected chapter HUD anchor');
  const replacement = [
    ' canopy=nil',
    " local title=''",
    ' if not menuOpen and s.story and s.story.active then',
    "  local target,quest,count",
    "  if s.story.node=='mond-watchtower' then",
    "   target,quest,count='mond-watchtower-1',s.story.quests['mond-watchtower-clear'],0",
    "  elseif s.story.node=='liyue-quarry-storage' then",
    "   target,quest,count='liyue-quarry-storage-keeper',s.story.quests['liyue-market-opening'],1",
    "  end",
    "  if quest and quest.status=='active' and quest.count==count then",
    '   for _,enemy in ipairs(s.enemies) do',
    '    if enemy.spawnId==target and C.canTargetEnemy(enemy) and math.abs(enemy.x-a.x)<=320 then',
    "     title=enemy.storyName..'　HP '..math.ceil(enemy.hp)..' / '..enemy.maxhp",
    '     break',
    '    end',
    '   end',
    '  end',
    ' end',
    " say('Info',title)",
    'end',
    "say('Timing',section=='art' and timing or '')",
  ].join(newline);
  return source.replace(anchor, () => replacement);
}
