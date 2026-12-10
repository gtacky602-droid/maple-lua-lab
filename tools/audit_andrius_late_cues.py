"""Read the actual P2 Web frame drawings and step the original Lua at 60 Hz."""
import argparse
import json
import sys
from itertools import product
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--game-root", required=True, type=Path)
p.add_argument("--out", required=True, type=Path)
p.add_argument("--blade-lock", type=int, default=60)
p.add_argument("--rain-lock", type=int, default=72)
p.add_argument("--sample-lag", type=int, choices=range(6), default=0)
args = p.parse_args()
sys.path[:0] = [str(args.game_root / "tools"), str(args.game_root)]
from measure_p2_boss_web import CASES, SESSIONS, prepare, roster
from runtime import native, runtime

lua, core = runtime(p2_trial=True)
s = core.new(16)
SESSIONS["late"] = {"lua": lua, "core": core, "state": s}
case = CASES["andrius"]
entry = next(r for r in roster() if r["bossId"] == case["boss"])
prepare("late", case, entry, "p2", 7244183)
_, spec = core.currentWeeklyBoss(s)
assert spec.moves["WA08"].lock == 60 and spec.moves["WA09"].lock == 72
spec.moves["WA08"].lock = args.blade_lock
spec.moves["WA09"].lock = args.rain_lock
base = core.checkpoint(s)
audit = lua.execute(Path(__file__).with_suffix(".lua").read_text(encoding="utf-8-sig"))
rows = []
for ident, (x, high) in product(["WA08", "WA09"], [(x, False) for x in [160, 400, 410, 550, 560, 800]] + [(x, True) for x in [98, 160, 800, 862]]):
    def trial(reaction, delay, still):
        r = native(audit(core, base, ident, x, high, reaction, delay, still, args.sample_lag))
        r["hits"] = r["hits"] or []
        return r
    control = trial(0, 0, True)
    rows.append(control)
    for reaction, delay in product([15, 24], [0, 15, 30]):
        r = trial(reaction, delay, False)
        if control["hits"]:
            first = control["hits"][0]["frame"]
            r["idleHit"] = first
            if r.get("input"):
                r["leadAfterInput"] = first - r["input"]
            if r.get("clear"):
                r["clearMargin"] = first - r["clear"]
        rows.append(r)
args.out.parent.mkdir(parents=True, exist_ok=True)
args.out.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf8")
for ident in ["WA08", "WA09"]:
    for r in rows:
        if r["id"]==ident and r["reaction"]==24 and r["delay"]==30:
            print(ident, r["x"], r["platform"], r["cue"], r.get("leadAfterInput"), r.get("clearMargin"), len(r["hits"]), r["dest"])
