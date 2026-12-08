import assert from 'node:assert/strict';

export function installStoryGuides(bundle, story) {
  const lf = bundle.includes('\r\n') ? '\r\n' : '\n';
  const block = (start, end) => {
    assert.equal(story.split(start).length, 2);
    const rest = story.split(start)[1];
    assert.equal(rest.split(end).length, 2);
    return (start + rest.split(end)[0]).trimEnd().replace('step.followCart and','theater.cartGuide and step.followCart and').replace(/\r?\n/g, lf);
  };
  const auxiliary = [
    'local function currentQuestGuides(s,f)',
    'local nodes,nextMilestone,nearbyChoice,questKillCounts=F,L,aS,dD',
    'local delivery,cooking,construction,theater,teaCase=cH,cI,aQ,bc,aT',
    block(' local function matchesKillStep(', ' local function recordKill('),
    block(' local function fieldTask(', ' local function progress('),
    'huntGuides(s,f)',
    'end',
  ].join(lf);
  const section = 'local function aa(s,go,fU,cr)';
  const entry = "if s.story.active then local n=F[s.story.node];f.location=n.name..'（本編試作）'";
  assert.equal(bundle.split(section).length, 2);
  assert.equal(bundle.split(entry).length, 2);
  return bundle.replace(section, auxiliary + lf + section).replace(entry, entry + lf + 'currentQuestGuides(s,f)');
}

// Reuse the field renderer's text pool for the tracked quest's current target.
export function showTrackedQuestGuide(source) {
  const lf = source.includes('\r\n') ? '\r\n' : '\n';
  const anchor = 'combatText(f.draws)';
  assert.equal(source.split(anchor).length, 2, 'Unexpected field text renderer');
  return source.replace(anchor, [
    'if not menuOpen and f.storyHunts and not f.storyForest and not f.storyContest then',
    ' local guide=f.storyHunts[quests[questChoice].id]',
    ' if guide and guide.x and guide.y then',
    '  local text=guide.name or (guide.spawn and "依頼の敵") or "調査地点"',
    '  if guide.action then text=text.."　"..guide.action:gsub("^Gで","Zで") end',
    '  f.draws[#f.draws+1]={kind="text",x=guide.x-f.camera,y=guide.y-100,text="▼ "..text,size=15,color="#ffe7a2"}',
    ' end',
    'end',
    anchor,
  ].join(lf));
}

export function syncGuideProps(bundle, cooking, construction) {
  const lf = bundle.includes('\r\n') ? '\r\n' : '\n';
  function replacePocket(name, next, text, close) {
    const header = 'modules["'+name+'"]=function()';
    const end = 'modules["'+next+'"]=function()';
    const parts = bundle.split(header);
    assert.equal(parts.length, 2);
    const contents = parts[1].split(end);
    assert.equal(contents.length, 2);
    assert.match(contents[0], close);
    bundle = [parts[0]+header, text.trimEnd().replace(/\r?\n/g, lf), 'end', end+contents[1]].join(lf);
  }
  replacePocket('story-cooking', 'story-book', cooking, /return M\s+end\s*$/);
  replacePocket('story-construction', 'story-lantern', construction, /return H\s+end\s+end\s*$/);
  const anchor = 'function D.recover(s,q,c)';
  assert.equal(bundle.split(anchor).length, 2);
  return bundle.replace(anchor, 'D.carried=n' + lf + anchor);
}
