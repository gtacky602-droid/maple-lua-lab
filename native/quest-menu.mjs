import assert from 'node:assert/strict';

// Keep the practice controls on the same row as Close and Quests so
// they leave the shared Notice label clear when reading quest guidance.
export function placeQuestMenuControls(source) {
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const quests = "anchor('Quests',-cw/2+195,-ch/2+166)";
  assert.equal(source.split(quests).length, 2, 'Unexpected MapleView quest menu');
  return source.replace(quests, [
    quests,
    "anchor('BossTrial',-cw/2+335,-ch/2+166)",
    "anchor('WolfTrial',-cw/2+485,-ch/2+166)",
  ].join(newline));
}
