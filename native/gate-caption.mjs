import assert from 'node:assert/strict';

// The native Arrival label displays one line. Keep the reason beside the gate name.
export function fitGateCaption(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const anchor = "hud.Arrival=anchor('Arrival',0,ch/2-78)";
  assert.equal(source.split(anchor).length, 2, 'Unexpected MapleView Arrival control');
  return source.replace(anchor, anchor + newline + 'hud.Arrival:SetSizeDelta(cw-500,64)');
}
