"""Attach read-only combat sensors to the exact formal headless controller."""

import argparse
import gzip
import json
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("harness", type=Path)
    p.add_argument("game", type=Path)
    p.add_argument("formal", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("skill", choices=("regular", "expert"))
    p.add_argument("start", type=int)
    p.add_argument("count", type=int)
    a = p.parse_args()
    root = a.harness.resolve()
    a.out.mkdir(exist_ok=True, parents=True)
    key = f"{a.skill}-{a.start}-{a.count}"
    replay = a.out / (key + ".jsonl.gz")
    if replay.exists():
        raise FileExistsError(replay)
    sys.argv = [
        "formal",
        "--game-root",
        str(a.game.resolve()),
        "--variant",
        "p2",
        "--boss",
        "andrius",
        "--skill",
        a.skill,
        "--seeds",
        str(a.count),
        "--seed-start",
        str(a.start),
        "--out",
        str(replay),
    ]
    sys.path.insert(0, str(root / "tools"))
    import measure_p2_boss_web as bench

    prepare = bench.prepare
    sensors = {}
    script = (
        Path(__file__)
        .with_name("observe_andrius_windows.lua")
        .read_text(encoding="utf-8-sig")
    )

    def install(sid, case, entry, variant, seed):
        receipt = prepare(sid, case, entry, variant, seed)
        env = bench.SESSIONS[sid]
        sensors[seed] = env["lua"].execute(script)(env["core"], env["state"])
        return receipt

    bench.prepare = install
    bench.main()
    rows = []
    with gzip.open(
        a.formal / f"p2-andrius-{a.skill}.jsonl.gz", "rt", encoding="utf8"
    ) as f:
        originals = {r["seed"]: r for r in map(json.loads, f)}
    with gzip.open(replay, "rt", encoding="utf8") as f:
        for r in map(json.loads, f):
            ref = originals[r["seed"]]["result"]
            for result in (r["result"], ref):
                result["opening"]["keys"].sort()  # Lua hash-table enumeration order.
            assert r["result"] == ref, r["seed"]
            rows.append(
                {
                    "seed": r["seed"],
                    "elapsedTicks": ref["elapsedTicks"],
                    "matchedFormal": True,
                    "sensors": bench.native(sensors[r["seed"]]),
                }
            )
    (a.out / (key + ".json")).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
