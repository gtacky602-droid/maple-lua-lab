import assert from 'node:assert/strict';

export function installLanternContest(bundle, contest, replayReward) {
  const header = 'modules["story-contest"]=function()';
  const nextModule = 'modules["story-sights"]=function()';
  const pieces = bundle.split(header);
  assert.equal(pieces.length, 2, 'Expected one contest module');
  const tail = pieces[1].split(nextModule);
  assert.equal(tail.length, 2, 'Expected the sights module after the contest');
  assert(/return (?:l|contest)\s+end\s+end\s*$/.test(tail[0]), 'Unexpected existing lantern contest footer');
  assert.match(contest, /^return function\(C\)/);
  assert.match(contest, /return contest\s+end\s*$/);
  if (replayReward) {
    const { exp, mora, level } = replayReward;
    assert([exp, mora, level].every(value => Number.isSafeInteger(value) && value > 0));
    const reward = 'local reward=q.contest.chapterReplayReward';
    assert.equal(contest.split(reward).length, 2, 'Expected the lantern replay reward anchor');
    contest = contest.replace(reward, reward + ` or {exp=${exp},mora=${mora},level=${level}}`);
  }
  const line = bundle.includes('\r\n') ? '\r\n' : '\n';
  return [
    pieces[0] + header,
    contest.trimEnd().replace(/\r?\n/g, line),
    'end',
    nextModule + tail[1],
  ].join(line);
}


// Keep the two combat phases and the reflection puzzle legible in solo.
export function showLanternContest(source) {
  const line = source.includes('\r\n') ? '\r\n' : '\n';
  const forestNotice = "if not menuOpen and frame.storyForest then say('Notice',frame.storyForest.message)";
  const forestPrompt = "elseif frame.storyNearbyForest then routeText='Z　'..frame.storyNearbyForest.label";
  const savePriority = 'not frame.storyForest or saveMessage';
  assert.equal(source.split(savePriority).length, 2, 'Missing save notice anchor');
  assert.equal(source.split(forestNotice).length, 2, 'Missing field notice anchor');
  assert.equal(source.split(forestPrompt).length, 2, 'Missing field prompt anchor');
  return source.replace(forestNotice, [
    forestNotice,
    "elseif not menuOpen and frame.storyContest then say('Notice',frame.storyContest.message)",
  ].join(line)).replace(forestPrompt, [
    forestPrompt,
    "  elseif frame.storyNearbyContest then routeText='Z　'..frame.storyNearbyContest.label",
  ].join(line)).replace(savePriority,
    '(not frame.storyForest and not frame.storyContest) or saveMessage');
}
