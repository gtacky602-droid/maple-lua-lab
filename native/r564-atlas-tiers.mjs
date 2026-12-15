import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

// R564 verification build: three-tier atlas (world -> nation -> area / island), the Mondstadt
// entrances of the wind-dragon arena and the Anemo Hypostasis, and no level check on ordinary gates.
// The packed tables come from tools/native_atlas (pack_tables.py); this module only places them.

const between = (text, start, end) => {
  assert.equal(text.split(start).length, 2, 'anchor: ' + start.slice(0, 60));
  assert.equal(text.split(end).length, 2, 'anchor: ' + end.slice(0, 60));
  const a = text.indexOf(start), b = text.indexOf(end);
  assert(a < b);
  return [text.slice(0, a), text.slice(a, b), text.slice(b)];
};

export function installAtlasTiers(view, lab) {
  const read = name => fs.readFileSync(path.join(lab, 'native', 'r564', name), 'utf8').replaceAll('\r\n', '\n');
  const directory = 'local directory={1,2,18,21,3,9,4,19,10,5,20,11,6,12,22,7,8,13,14,15,23,16,24,17}\n';
  assert.equal(view.split(directory).length, 2);
  view = view.replace(directory, '');   // atlasUi takes its local slot
  // atlasUi needs shortText, ctl and hud: place it right before the first user of the atlas.
  let [head, , tail] = between(view, " local show=menuOpen and section=='map' and not workshop and not hud.config\n", ' local q=quests[questChoice]\n');
  view = head + read('atlas-render.lua') + tail;
  [head, , tail] = between(view, 'local function selectRegion(i)\n', "hud.Mini=anchor('Mini'");
  view = head + read('atlas-handlers.lua') + tail;
  const slot = 'local function slotName(id)\n';
  assert.equal(view.split(slot).length, 2);
  view = view.replace(slot, read('atlas-ui.lua') + slot);
  return view;
}

// The story graph stays in MapleInit001. The atlas (69 maps) no longer fits beside it under the script
// ceiling, so it moves to the end of MapleInit006, which runs after every other table is in place.
export function installTables(src, packed) {
  const lines = src.get('MapleInit001').split('\n');
  const graph = lines.findIndex(l => l.startsWith('refs[78]=readTable("'));
  const geo = lines.findIndex(l => l.startsWith('for k,v in pairs(readTable("') && l.endsWith(' do ctx.geo[k]=v end'));
  assert(graph >= 0 && geo >= 0);
  lines[graph] = 'refs[78]=readTable("' + packed.graph + '")';
  lines.splice(geo, 1);
  const tail = 'ctx.geo=ctx.geo or {}\nend';
  const last = src.get('MapleInit006');
  assert(last.endsWith(tail) || last.endsWith(tail + '\n'));
  const at = last.lastIndexOf(tail);
  return [['MapleInit001', lines.join('\n')],
          ['MapleInit006', last.slice(0, at) + 'ctx.geo=ctx.geo or {}\nfor k,v in pairs(readTable("' + packed.geo + '")) do v.index=k;ctx.geo[k]=v end\nend' + last.slice(at + tail.length)]];
}

// Ordinary gates, fast travel and the route planner stop comparing the player's level with the
// destination's level. Boss arenas (story.bossNodes) keep their check: boss entry rules are unchanged.
export function openGatesByLevel(logic) {
  const edits = [
    ["function C.atlasGateRestriction(s,eM,D,fc)\nlocal destination=F[D.to]\nif(fc or s.progression.level)<destination.level then return'必要Lv'..destination.level end",
     "function C.levelGate(n)\nif not C.bossArenas then C.bossArenas={};for _,id in pairs(ep.bossNodes)do C.bossArenas[id]=true end end\nreturn C.bossArenas[n.id] and n.level or 0\nend\nfunction C.atlasGateRestriction(s,eM,D,fc)\nlocal destination=F[D.to]\nif(fc or s.progression.level)<C.levelGate(destination)then return'必要Lv'..destination.level end"],
    ["elseif not s.progression or s.progression.level<n.level then aM='必要レベル '..n.level",
     "elseif not s.progression or s.progression.level<C.levelGate(n)then aM='必要レベル '..n.level"],
    ["if not s.progression or s.progression.level<n.level then s.storyNotice='必要レベル '..n.level..' に達していません。';return end",
     "if not s.progression or s.progression.level<C.levelGate(n)then s.storyNotice='必要レベル '..n.level..' に達していません。';return end"],
  ];
  for (const [before, after] of edits) {
    assert.equal(logic.split(before).length, 2, 'Unexpected MapleLogic004: ' + before.slice(0, 50));
    logic = logic.replace(before, after);
  }
  return logic;
}
