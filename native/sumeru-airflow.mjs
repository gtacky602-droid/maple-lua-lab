import assert from 'node:assert/strict';

export function connectAirflowPuzzle(source) {
  const lf = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = [
    ["  elseif portal and portal.automaticArrival then", [
      '  elseif frame.storyAirflow then',
      "   routeText='Z　調整する'..(frame.storyAirflow.confirm and '　　E　'..(frame.storyAirflow.confirmLabel or '決定する') or '')",
      "  elseif portal and portal.automaticArrival then",
    ].join('\n')],
    ["elseif section=='quest'then say('Notice',questText())", [
      'elseif not menuOpen and frame.storyAirflow then',
      " local airflow=frame.storyAirflow",
      " say('Notice',frame.storyNotice or (airflow.selection..'　'..airflow.result))",
      "elseif section=='quest'then say('Notice',questText())",
    ].join('\n')],
    ["bind('KeyboardCharacterSkill1KeyDown',function()if menuOpen then use()else castSelected()end end)", [
      "bind('KeyboardCharacterSkill1KeyDown', function()",
      ' if menuOpen then use();return end',
      ' local airflow=C.frame(s).storyAirflow',
      " if airflow and airflow.confirm then C.action(s,'story_airflow_commit')",
      ' else castSelected() end',
      'end)',
    ].join('\n')],
    ["not frame.storyForest and not frame.storyContest",
     "not frame.storyForest and not frame.storyContest and not frame.storyAirflow"],
  ];
  for (const [oldValue, newValue] of edits) {
    const anchor = oldValue.replaceAll('\n', lf);
    assert.equal(source.split(anchor).length, 2, 'Unexpected airflow control anchor: ' + oldValue);
    source = source.replace(anchor, newValue.replaceAll('\n', lf));
  }
  return source;
}
