"""Summarise browser traces; preserve misses, neighbouring hits, HP and holdout split."""

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
from statistics import mean, median, quantiles


def measure(rows):
    ticks = sum(r["elapsed"] for r in rows)
    wins = [r for r in rows if r["stop"] == "kill"]
    times = [r["elapsed"] / 60 for r in wins]
    pulses = defaultdict(lambda: dict(total=0, hits=0, elsewhere=0, damage=0))
    casts = defaultdict(int)
    for r in rows:
        if r["stop"] == "kill":
            assert sum(p[2] for p in r["pulses"]) == r["enemyHP"], r["seed"]
        for _, key, *_ in r["casts"]:
            casts[key] += 1
        for _, key, damage, hits, *_ in r["pulses"]:
            rec = pulses[key]
            rec["total"] += 1
            rec["hits"] += damage > 0
            rec["elsewhere"] += not damage and hits > 0
            rec["damage"] += damage
    return dict(
        runs=len(rows),
        kills=len(wins),
        timeouts=sum(r["stop"] == "timeout" for r in rows),
        t_mean=mean(times),
        t_median=median(times),
        t_p90=quantiles(times, n=10, method="inclusive")[8],
        first_hit_s=mean(r["firstHit"] / 60 for r in wins),
        cast_to_kill=mean((r["elapsed"] - r["firstCast"]) / 60 for r in wins),
        hit_to_kill=mean((r["elapsed"] - r["firstHit"]) / 60 for r in wins),
        attack_fraction=sum(r["activeTicks"] for r in rows) / ticks,
        lock_fraction=sum(r["lockedTicks"] for r in rows) / ticks,
        move_fraction=sum(r["travelTicks"] for r in rows) / ticks,
        ground_fraction=sum(r["groundTicks"] for r in rows) / ticks,
        damage_taken=mean(sum(e[1] for e in r["taken"]) for r in rows),
        hits_taken=mean(len(r["taken"]) for r in rows),
        dodge_inputs=sum(r.get("dodgeInputs", 0) for r in rows),
        casts=dict(casts),
        pulses=dict(pulses),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sample", type=Path)
    p.add_argument("model", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    models = json.loads(args.model.read_bytes())["ordinary"]
    result = {}
    raw = []
    for level in (13, 38):
        rows = [
            json.loads(gzip.decompress(f.read_bytes()))
            for f in sorted(args.sample.glob(f"L{level}-s*.json.gz"))
        ]
        assert len(rows) == 30 and len({r["seed"] for r in rows}) == 30
        raw.extend(rows)
        model = next(
            r
            for r in models
            if (r["scenario"], r["level"], r["skill"], r["gear"], r["party"])
            == ("P2", level, "average", "standard", "solo")
        )
        measured = measure(rows)
        train, held = measure(rows[:15]), measure(rows[15:])
        factor = train["t_mean"] / model["time_mean"]
        result[level] = dict(
            model=model,
            browser=measured,
            calibration=dict(
                training_first_15_factor=factor,
                heldout_last_15_mean=held["t_mean"],
                adjusted_mean=model["time_mean"] * factor,
                heldout_error_seconds=model["time_mean"] * factor - held["t_mean"],
            ),
        )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "all-seeds.json.gz").write_bytes(
        gzip.compress(json.dumps(raw, separators=(",", ":")).encode(), mtime=0)
    )
    (args.out / "results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
