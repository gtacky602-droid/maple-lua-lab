import assert from 'node:assert/strict';

function replaceOnce(source, before, replacement) {
  const line = source.includes('\r\n') ? '\r\n' : '\n';
  const old = before.join(line);
  assert.equal(source.split(old).length, 2, 'Unexpected Lua anchor: ' + before[0]);
  return source.replace(old, () => replacement.join(line));
}

export function installCanopyReplayRewards(scripts, progression, spec) {
  const reward = spec.chapterReplayReward;
  assert(Number.isSafeInteger(reward.exp) && reward.exp > 0);
  assert(Number.isSafeInteger(reward.mora) && reward.mora > 0);
  const helper = progression.match(/^ function C\.grantChapterReplay\(s,reward,enemy\)\r?\n[\s\S]+?^ end$/m);
  assert(helper, 'Shared chapter reward helper is missing');

  const oldDrop = [
    'C.onKill=function(s,e)',
    'if onKill then onKill(s,e)end',
    'if not s.campaign then return end',
    'I(s)',
    'if aI(s,100)>(e.boss and 25 or 1)then return end',
  ];
  const combat = replaceOnce(scripts.get('MapleLogic000'), oldDrop, [
    'function C.dropHuntArtifact(s,e)',
    'I(s)',
  ]);
  const dropEnd = [
    "s.inventory.message='聖遺物が落ちました。近づくと回収します。'",
    'end',
    'function C.action(s,aJ)',
  ];
  const loot = replaceOnce(combat, dropEnd, [
    ...dropEnd.slice(0, 2),
    ...oldDrop.slice(0, -1),
    'if aI(s,100)<=(e.boss and 25 or 1)then C.dropHuntArtifact(s,e)end',
    'end',
    dropEnd[2],
  ]);
  scripts.set('MapleLogic000', replaceOnce(loot, ['local function k(D)', 'local j=a.gap'], [
    ...helper[0].split(/\r?\n/),
    'local function k(D)',
    'local j=a.gap',
  ]));

  const finish = 'if c.presentationOnly or c.questRewardsOnly then return end';
  scripts.set('MapleLogic009', replaceOnce(scripts.get('MapleLogic009'), [finish], [
    `if not k and c.id==${JSON.stringify(spec.id)} then`,
    ` local quest=s.story.quests[${JSON.stringify(spec.storyWindow.quest)}]`,
    ` if quest and quest.status=='complete' then C.grantChapterReplay(s,{exp=${reward.exp},mora=${reward.mora}},e)end`,
    'end',
    finish,
  ]));
  scripts.set('MapleView', replaceOnce(scripts.get('MapleView'), [
    "if canopy then say('Notice',canopy.label or '')",
  ], [
    'local replay=s.chapterReplayNotice',
    "if not menuOpen and replay and replay.node==s.story.node and s.t<replay.ends then say('Notice',replay.text)",
    "elseif canopy then say('Notice',canopy.label or '')",
  ]));
}
