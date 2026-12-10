"""Replay visible warning to last active frame at nine floor positions and six latencies."""

import argparse
import gzip
import json
from itertools import product
from pathlib import Path

from measure_p2_boss_web import CASES, SESSIONS, prepare, roster

from runtime import native, runtime


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--game-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument(
        "--floor-cue-tick",
        type=int,
        help="Diagnostic VM only: lock WA04/05 on this tick",
    )
    p.add_argument(
        "--sample-lag",
        type=int,
        choices=range(6),
        default=0,
        help="Extra ticks before the browser receives the first visible cue",
    )
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    case = CASES["andrius"]
    entry = next(x for x in roster() if x["bossId"] == case["boss"])
    lua, core = runtime(p2_trial=True)
    state = core.new(16)
    SESSIONS["case"] = {"lua": lua, "core": core, "state": state}
    prepare("case", case, entry, "p2", 7244183)
    if args.floor_cue_tick is not None:
        assert 1 <= args.floor_cue_tick <= 42
        _, spec = core.currentWeeklyBoss(state)
        assert spec.moves["WA04"].lock == 42 and spec.moves["WA05"].lock == 54
        for ident in ("WA04", "WA05"):
            spec.moves[ident].lock = args.floor_cue_tick
    baseline = core.checkpoint(state)
    run = lua.execute(Path(__file__).with_suffix(".lua").read_text(encoding="utf8"))
    rows = []
    for move, x, reaction, delay, cue in product(
        ["WA04", "WA05"],
        [40, 200, 360, 440, 480, 520, 600, 760, 920],
        [15, 24],
        [0, 15, 30],
        ["line", "title"],
    ):
        for route in ("still", "walk", "jump", "walk-dodge"):
            rows.append(
                native(
                    run(
                        core,
                        baseline,
                        move,
                        x,
                        1 if x < 480 else -1,
                        reaction,
                        delay,
                        route,
                        cue,
                        args.sample_lag,
                    )
                )
            )
    # An already safe cell is not an evasion success.
    groups = {}
    for r in rows:
        g = groups.setdefault(
            (r["id"], r["px"], r["reaction"], r["delay"], r["cue"]), {}
        )
        g[r["route"]] = r
    counts = {}
    for (move, x, reaction, delay, cue), g in groups.items():
        if g["still"]["damage"] == 0:
            continue
        k = f"{move}/{cue}/{reaction}+{delay}"
        row = counts.setdefault(
            k,
            {
                "threatened": 0,
                "any": 0,
                **dict.fromkeys(["walk", "jump", "walk-dodge"], 0),
            },
        )
        row["threatened"] += 1
        row["any"] += any(g[t]["damage"] == 0 for t in ("walk", "jump", "walk-dodge"))
        for t in ("walk", "jump", "walk-dodge"):
            row[t] += g[t]["damage"] == 0
    (args.out / "wolf-latency.json").write_text(
        json.dumps({"cases": len(rows), "counts": counts}, indent=2), encoding="utf8"
    )
    (args.out / "wolf-latency-rows.json.gz").write_bytes(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
    )
    print(len(rows), len(groups), counts)


if __name__ == "__main__":
    main()
