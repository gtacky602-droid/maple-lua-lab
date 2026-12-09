import assert from 'node:assert/strict';

function replaceUnique(source, anchor, replacement) {
  assert.equal(source.split(anchor).length, 2, 'Unexpected Lua anchor: ' + anchor.slice(0, 90));
  return source.replace(anchor, () => replacement);
}

function readSection(source, start, end) {
  const lines = source.split(start);
  assert.equal(lines.length, 2, 'Missing chapter replay source: ' + start);
  assert(lines[1].includes(end), 'Missing chapter replay terminator: ' + end);
  return start + lines[1].split(end)[0];
}

export function installEarlyChapterReplay(scripts, storySource, storyNodes) {
  const story = storySource.replaceAll('\r\n', '\n');
  const nodeConfig = storyNodes.filter(node => node.chapterReplay).map(({ id, chapterReplay }) => {
    const { x, phase, enemy, reward } = chapterReplay;
    assert([x, phase, reward.exp, reward.mora].every(Number.isSafeInteger));
    assert.match(enemy, /^[a-z0-9-]+$/);
    return `if n.id==${JSON.stringify(id)} then n.chapterReplay={x=${x},phase=${phase},enemy=${JSON.stringify(enemy)},reward={exp=${reward.exp},mora=${reward.mora}}} end`;
  });
  assert.equal(nodeConfig.length, 2);
  let logic = scripts.get('MapleLogic004').replaceAll('\r\n', '\n');
  const edit = (before, after) => { logic = replaceUnique(logic, before, after); };
  edit('F[n.id]=n', [...nodeConfig, 'F[n.id]=n'].join('\n'));
  const eligibility = readSection(story, ' function C.chapterReplayAvailable', ' local function cleared');
  edit('local function ex(s,n)', eligibility + 'local function ex(s,n)');
  edit('if n.keepOtherEnemies then return false end', 'if n.keepOtherEnemies or s.chapterReplay==n.id then return false end');
  edit('local function ao(s,n,bK,ek,ad)', 'local function ao(s,n,bK,ek,ad,replayTarget)');
  edit("not(G.cargo and ek and ek[G.cargo])then", "not(G.cargo and ek and ek[G.cargo]) and (not replayTarget or G.id==replayTarget) then");
  const enemyInsert = 'if C.applyOrdinaryFieldHp then C.applyOrdinaryFieldHp(e,n,G)end\ns.enemies[#s.enemies+1]=e';
  edit(enemyInsert, enemyInsert.replace('\ns.enemies', '\nif replayTarget then e.rewardMora=0 end\ns.enemies'));
  edit('local function cb(s,id,cs,cU,cV)\naO(s)', 'local function cb(s,id,cs,cU,cV)\naO(s)\ns.chapterReplay=nil');
  const collect = "if key=='story_collect'then\nif s.paused or not s.story.active then return end\nlocal A=F[s.story.node]\n";
  const interaction = readSection(story, '   if C.chapterReplayNearby(s,node) then', '   for _,hint in ipairs(node.hints');
  edit(collect, collect + interaction.replace(/\bnode\b/g, 'A').replace('spawnEnemies(', 'ao('));
  const payout = readSection(story, ' function C.onKill(s,e)\n  if s.chapterReplay then', '  if onKill then onKill(s,e) end');
  edit('function C.onKill(s,e)\nif onKill then onKill(s,e)end', payout.replace('nodes[s.chapterReplay]', 'F[s.chapterReplay]') + 'if onKill then onKill(s,e)end');
  const clue = 'elseif C.dailyNearbyClue then\nf.storyNearbyClue=C.dailyNearbyClue(s)\nend\n';
  const drawing = readSection(story, '   if C.chapterReplayAvailable(s,n) then', '   for _,q in ipairs(data.quests)');
  edit(clue, clue + drawing.replace(/\bmarkers\b/g, 'j'));
  scripts.set('MapleLogic004', logic);

  let view = scripts.get('MapleView').replaceAll('\r\n', '\n');
  view = replaceUnique(view, "  elseif frame.storyNearbyContest then routeText='Z　'..frame.storyNearbyContest.label",
    "  elseif frame.storyNearbyContest then routeText='Z　'..frame.storyNearbyContest.label\n  elseif frame.storyNearbyClue and frame.storyNearbyClue.id=='chapter-replay' then routeText='Z　'..frame.storyNearbyClue.label");
  view = replaceUnique(view, "if quest and quest.status=='active' and quest.count==count then",
    "if target and (s.chapterReplay==s.story.node or quest and quest.status=='active' and quest.count==count) then");
  view = replaceUnique(view, "if not menuOpen and replay and replay.node==s.story.node and s.t<replay.ends then say('Notice',replay.text)",
    "local showReplay=not menuOpen and replay and replay.node==s.story.node and s.t<replay.ends\nif showReplay then say('Notice',replay.text)");
  view = replaceUnique(view, '(not frame.storyForest and not frame.storyContest and not frame.storyAirflow)',
    '(not showReplay and not frame.storyForest and not frame.storyContest and not frame.storyAirflow)');
  scripts.set('MapleView', view);
}
