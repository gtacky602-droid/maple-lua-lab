import assert from 'node:assert/strict';

function replaceOnce(source, anchor, replacement) {
  const normalize = value => source.includes('\r\n') ? value.replaceAll('\n', '\r\n') : value;
  assert.equal(source.split(normalize(anchor)).length, 2, 'Unexpected cave guidance anchor: ' + anchor);
  return source.replace(normalize(anchor), normalize(replacement));
}

export function installCaveQuestGuidance(scripts) {
  const logic = 'MapleLogic001';
  const view = 'MapleView';
  assert.match(scripts.get('MapleInit002'), /refs\[79\]=modules\["story-cave"\]\(\)\s+refs\[80\]=\(refs\[79\]\)\(refs\[1\]\)/);
  const logicAnchor = "local function M(s,k)\nlocal F=s.actors[s.active]\nreturn F.hp>0 and math.abs(F.x-k.x)<56 and math.abs(F.y-k.y)<30";
  const nextLogic = replaceOnce(scripts.get(logic), logicAnchor,
    'function z.objective(count) return A[count] end\n\n' + logicAnchor);
  let nextView = scripts.get(view);
  const edits = [
    ['local questChoice,questHint=1,nil', 'local questChoice,questHint,caveHintContext=1,nil,nil'],
    ["if status=='active'and state.count<q.goal then",
     `if status=='active' and q.cave then
 local count=state.count
 if s.caveFall then return'objective','床が崩れて落下中です。着地すると下層の鉱石を拾えます。' end
 local destination=count>=q.goal and q.hub or count==3 and q.cave.depth or q.target
 local objective=ctx.refs[80].objective(count)
 if node~=destination then return'travel',destination,count>=q.goal and objective or nil end
 if count>=q.goal then return'report',q.closing end
 return'objective',objective
end
if status=='active'and state.count<q.goal then`],
    ["local action,value=questStep()\nif questHint then return questHint end",
     `local action,value,objective=questStep()
local cave=quests[questChoice].cave
if questHint and (not cave or (caveHintContext and caveHintContext[1]==action and caveHintContext[2]==value and caveHintContext[3]==(s.story and s.story.node))) then return questHint end
if action=='travel' and objective then return objective..'　目的地「'..(locations[value] or value)..'」' end`],
    ["local q=quests[questChoice];local action,value=questStep()\nquestHint=nil",
     "local q=quests[questChoice];local action,value=questStep()\nquestHint=nil\ncaveHintContext=q.cave and {action,value,s.story and s.story.node} or nil"],
    ["elseif frame.storyNearbyForest then routeText='Z　'..frame.storyNearbyForest.label",
     "elseif frame.storyNearbyCave then routeText='Z　'..frame.storyNearbyCave.label\n  elseif frame.storyNearbyForest then routeText='Z　'..frame.storyNearbyForest.label"]
  ];
  for (const [anchor, replacement] of edits) nextView = replaceOnce(nextView, anchor, replacement);
  scripts.set(logic, nextLogic);
  scripts.set(view, nextView);
  return [logic, view];
}
