"""Replay the same public cue policy against the Web game's current standard source."""

import argparse, gzip, itertools, json
from pathlib import Path
from audit_packed_wind_rain import SPOTS
from runtime import runtime, native
from experience import LEVELS

p = argparse.ArgumentParser()
p.add_argument("out", type=Path)
args = p.parse_args()
vm, c = runtime()
s = c.new(16)
c.action(s, "story_start")
c.grantExp(s, LEVELS[23]["maple_reference_total_exp_to_reach"], "quest")
save = c.checkpoint(s)
audit = vm.execute(
    Path(__file__)
    .with_name("audit_andrius_late_cues.lua")
    .read_text(encoding="utf-8-sig")
)
rows = []
for move, (x, high) in itertools.product(["WA08", "WA09"], SPOTS):
    for r, d, still in [(0, 0, True)] + [
        (r, d, False) for r, d in itertools.product([15, 24], [0, 15, 30])
    ]:
        v = native(audit(c, save, move, x, high, r, d, still, 5))
        rows.append(v)
        assert v["cue"] - 1 == (26 if move == "WA08" else 71)
        assert v["locked"] - 1 == (26 if move == "WA08" else 72)
        if not still:
            assert not v["hits"], v
args.out.write_bytes(
    gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
)
