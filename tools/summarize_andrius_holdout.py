"""Validate sealed policy inputs, pack the trial evidence and report Wilson bounds."""

import argparse
import gzip
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path


def seed(index):
    h = hashlib.sha256(f"maple-boss-benchmark:{7244183 + index}".encode()).digest()
    return 1 + int.from_bytes(h[:8], "big") % 2147483646


def wilson(w, n):
    z = 1.959963984540054
    p = w / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [
        0.0 if w == 0 else max(0, mid - half),
        1.0 if w == n else min(1, mid + half),
    ]


def mean_interval(values):
    # These sizes correspond to the registered n=30 holdout and n=3 pairs.
    critical = {2: 12.706204736, 3: 4.302652730, 30: 2.045229642}
    n = len(values)
    if n not in critical:
        return None
    offset = critical[n] * statistics.stdev(values) / math.sqrt(n)
    avg = statistics.mean(values)
    return [avg - offset, avg + offset]


def summary(rows):
    winners = [r for r in rows if r["end"] == "win"]
    times = [r["ticks"] / 60 for r in winners]
    return {
        "n": len(rows),
        "wins": len(winners),
        "winFraction": len(winners) / len(rows),
        "wilson95": wilson(len(winners), len(rows)),
        "winMeanSeconds95T": mean_interval(times),
        "allMeanSeconds95T": mean_interval([r["ticks"] / 60 for r in rows]),
        "outcomes": dict(Counter(r["end"] for r in rows)),
        "winSeconds": {
            "min": min(times),
            "median": statistics.median(times),
            "mean": statistics.mean(times),
            "max": max(times),
        }
        if times
        else None,
        "dpsMean": statistics.mean(r["dps"] for r in rows),
        "distinctFinishTicks": sorted({r["ticks"] for r in rows}),
        "distinctWinDps": sorted({round(r["dps"], 5) for r in winners}),
        "distinctTimeline10sPositionAndPartyHp": len(
            {
                json.dumps([[x["x"], x["y"], x["actor"], x["party"]] for x in r["log"]])
                for r in rows
            }
        ),
        "distinctIncomingPatterns": len(
            {
                json.dumps(
                    [
                        [round(h["t"], 4), h["actor"], h["source"], h["damage"]]
                        for h in r["taken"]
                    ]
                )
                for r in rows
            }
        ),
        "milestones": {
            str(p): {
                "reached": sum(str(p) in r["milestones"] for r in rows),
                "seconds": sorted(
                    {
                        r["milestones"][str(p)] / 60
                        for r in rows
                        if str(p) in r["milestones"]
                    }
                ),
            }
            for p in (75, 50, 25)
        },
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("raw", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()

    def read(index, lag):
        r = json.loads((a.raw / f"lag{lag}-{index}.json").read_bytes())
        assert (r["index"], r["seed"], r["lagTicks"], r["policy"]) == (
            index,
            seed(index),
            lag,
            "platform-markers",
        )
        assert (
            r["setup"]["actors"] == [[126, 369], [75, 342]]
            and r["first"]["hp"] == 145700
        )
        assert sum(r["damage"].values()) + r["remaining"] == 145700
        if lag:
            assert r["deliveries"] > 0
        return r

    primary = [read(i, 0) for i in range(30, 60)]
    assert len({x["seed"] for x in primary}) == 30 and not (
        {x["seed"] for x in primary} & {seed(i) for i in range(30)}
    )
    pair = {lag: [read(i, lag) for i in range(30, 33)] for lag in (0, 15, 30)}
    combined = primary + pair[15] + pair[30]
    assert {r["codeSha256"] for r in combined} == {
        "3b7e52ad3a1918b7af6848427696e42dea7c717206eda012149a12c9a2518bb7"
    }
    rows = [
        {
            "index": r["index"],
            "seed": r["seed"],
            "delayTicks": r["lagTicks"],
            "outcome": r["end"],
            "seconds": r["ticks"] / 60,
            "bossHp": r["remaining"],
            "dps": r["dps"],
            "milestoneTicks": r["milestones"],
        }
        for r in combined
    ]
    a.out.mkdir(exist_ok=True, parents=True)
    raw = gzip.compress(
        (
            "\n".join(
                json.dumps(r, ensure_ascii=False, separators=(",", ":"))
                for r in combined
            )
            + "\n"
        ).encode(),
        mtime=0,
    )
    (a.out / "trials.jsonl.gz").write_bytes(raw)
    report = {
        "policyCommit": "92a08b29",
        "policySha256": primary[0]["codeSha256"],
        "rawSha256": hashlib.sha256(raw).hexdigest(),
        "developmentSeedIndices": [0, 20],
        "earlierFormalIndices": [0, 29],
        "holdoutRange": [30, 59],
        "pairedIndices": [30, 31, 32],
        "primary": summary(primary),
        "paired": {str(k): summary(v) for k, v in pair.items()},
        "trials": rows,
    }
    (a.out / "holdout.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    print(report["primary"])


if __name__ == "__main__":
    main()
