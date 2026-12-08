import assert from 'node:assert/strict';

export function installStoryForest(bundle, forest) {
  const startMarker = 'modules["story-forest"]=function()';
  const endMarker = 'modules["story-contest"]=function()';
  const old = bundle.split(startMarker);
  assert.equal(old.length, 2, 'Expected one story-forest module');
  const remaining = old[1].split(endMarker);
  assert.equal(remaining.length, 2, 'Expected story-contest after story-forest');
  assert.match(remaining[0], /function F\.observe\(/);
  assert.match(remaining[0], /return F\s+end\s+end\s*$/);
  assert.match(forest, /^return function\(C\)/);
  assert.match(forest, /return F\s+end\s*$/);
  const line = bundle.includes('\r\n') ? '\r\n' : '\n';
  return [
    old[0] + startMarker,
    forest.trimEnd().replace(/\r?\n/g, line),
    'end',
    endMarker + remaining[1],
  ].join(line);
}

// Invalidate the shared map cache each time a new room clue is found.
export function revealForestRoomNames(bundle) {
  const line = bundle.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    ['local function cQ(s)', [
      'local function cQ(s)',
      "local forestQuest=quests['inazuma-torii-maze']",
      'local progress=s.story.quests[forestQuest.id]',
      'local rooms=forestQuest.forest.rooms',
      'local learned=progress and math.min(progress.count,#rooms) or 0',
    ].join(line)],
    ['local av={}', "local av={tostring(learned),':'}"],
    ['if df and df.key==key then return df.graph,df.revision end', [
      'if df and df.key==key then return df.graph,df.revision end',
      'local roomLabels={}',
      'for i=1,learned do local room=rooms[i];roomLabels[room.node]=room.name end',
    ].join(line)],
    ['local dI=dC(A)', [
      'local dI=dC(A)',
      "if roomLabels[A.id] then dI.name=A.name..'（'..roomLabels[A.id]..'）' end",
    ].join(line)],
  ];
  for (const [anchor, replacement] of edits) {
    assert.equal(bundle.split(anchor).length, 2, 'Unexpected story graph anchor: ' + anchor);
    bundle = bundle.replace(anchor, replacement);
  }
  return bundle;
}

export function showForestClues(source) {
  const line = source.includes('\r\n') ? '\r\n' : '\n';
  const notice = "if section=='quest'then say('Notice',questText())";
  const arrival = "elseif portal and portal.automaticArrival then";
  const saveNotice = 'archiveAge<noticeUntil and not menuOpen';
  assert.equal(source.split(notice).length, 2, 'Unexpected quest notice control');
  assert.equal(source.split(arrival).length, 2, 'Unexpected field prompt control');
  assert.equal(source.split(saveNotice).length, 2, 'Unexpected save notice control');
  return source.replace(notice, [
    "if not menuOpen and frame.storyForest then say('Notice',frame.storyForest.message)",
    "elseif section=='quest'then say('Notice',questText())",
  ].join(line)).replace(arrival, [
    "elseif frame.storyNearbyForest then routeText='Z　'..frame.storyNearbyForest.label",
    '  ' + arrival,
  ].join(line)).replace(saveNotice,
    saveNotice + " and (not frame.storyForest or saveMessage~='進行の保存を受け付けました')");
}
