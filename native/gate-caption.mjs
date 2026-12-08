import assert from 'node:assert/strict';

export function fitGateCaption(source) {
  const edits = [
    ["routeText=portal.name..'　｜　'..portal.reason", "routeText=portal.name..'\\n'..portal.reason"],
    [
      "hud.Arrival=anchor('Arrival',0,ch/2-78)",
      "hud.Arrival=anchor('Arrival',0,ch/2-86)\nhud.Arrival:SetSizeDelta(cw-500,64)",
    ],
  ];
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  for (const [before, after] of edits) {
    assert.equal(source.split(before).length, 2, 'Unexpected MapleView source: ' + before);
    source = source.replace(before, after.replaceAll('\n', newline));
  }
  return source;
}
