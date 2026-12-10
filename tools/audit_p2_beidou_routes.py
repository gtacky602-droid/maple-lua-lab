"""Replay R493's actual-control route audit on P2 hard with the Lv58 earned loadout."""

import argparse
import gzip
import json
from itertools import product
from pathlib import Path
from measure_p2_boss_web import prepare, CASES, SESSIONS, roster
from runtime import runtime, native


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--game-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    case = CASES["beidou-hard"]
    entry = next(x for x in roster() if x["bossId"] == case["boss"])
    vm, c = runtime(p2_trial=True)
    s = c.new(16)
    SESSIONS["case"] = {"lua": vm, "core": c, "state": s}
    stats = prepare("case", case, entry, "p2", 7244183)
    backup = c.checkpoint(s)
    code = (a.game_root / "tools/audit_beidou_duel.lua").read_text(encoding="utf8")
    code = code.replace("return function(C,exp)", "return function(C,save)")
    start = code.index("  local s=C.new(16)")
    end = code.index("  local run=assert(s.endgameRun,mode);")
    code = (
        code[:start]
        + """  local s=C.restore(save,16)
  C.enterStoryNode(s,'liyue-harbor')
  C.enterStoryNode(s,'liyue-stygian-deck')
  C.action(s,'stygian_start:beidou:hard:troupe')
  assert(s.actors[1].maxhp==992 and s.endgameRun.boss.maxhp==500100)
"""
        + code[end:]
    )
    code = code.replace("  a.inv=0 --", "  a.hp=a.maxhp; a.inv=0 --")
    audit = vm.execute(code)(c, backup)
    rows = []
    for move, d, edge in product(
        ("baited", "quiet", "overhead", "sweep", "wakeBait", "wakeOver"),
        (-1, 1),
        (False, True),
    ):
        for policy in ["idle", "walk", "jump", "walkJump", "dodge"]:
            for r, t in (
                [(0, 0)] if policy == "idle" else product([15, 24], [0, 15, 30])
            ):
                rows.append(native(audit.route("hard", move, d, edge, r, t, policy)))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "routes.json.gz").write_bytes(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
    )
    summary = {}
    for key in sorted(set(x[1] for x in rows)):
        group = [x for x in rows if x[1] == key]
        summary[key] = {
            "leadTicks": group[0][7],
            "idleDamage": [x[8] - x[9] for x in group if x[6] == "idle"],
            "unhurtAtMaxLag": {
                q: sum(x[8] == x[9] for x in group if x[6] == q and x[4:6] == [24, 30])
                for q in ["walk", "jump", "walkJump", "dodge"]
            },
        }
    (a.out / "summary.json").write_text(
        json.dumps(
            {"count": len(rows), "start": stats["actors"], "moves": summary}, indent=2
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
