"""Summarize seed-level outcomes from the browser, preserving timeout and HP separately."""

import argparse, gzip, hashlib, json, statistics
from pathlib import Path
from math import sqrt


def interval(k, n):
    z = 1.95996398454
    q = k / n
    mid = q + z * z / (2 * n)
    span = z * sqrt(q * (1 - q) / n + z * z / (4 * n * n))
    return [
        round(max(0, mid - span) / (1 + z * z / n) * 100, 2),
        round(min(mid + span, 1 + z * z / n) / (1 + z * z / n) * 100, 2),
    ]


def report(path, expected):
    with gzip.open(path, "rt", encoding="utf8") as f:
        records = [json.loads(line) for line in f]
    assert len(records) == expected and len({r["seed"] for r in records}) == expected
    rows = []
    for r in records:
        b = r["result"]
        elapsed = b["elapsedTicks"] / 60
        dealt = r["setup"]["bossHp"] - b["bossHp"]
        terminal = b["terminalState"]
        rows.append(
            dict(
                seed=r["seed"],
                won=b["outcome"] == "win",
                seconds=elapsed,
                receivedPartyHP=b["actorHp"],
                enemyRemaining=b["bossHp"],
                dealt=dealt,
                effectiveDps=round(dealt / elapsed, 3),
                death=b["deathCause"],
                terminal=terminal,
            )
        )
    totals = {}
    for label, g in [("first10", rows[:10]), ("last20", rows[10:]), ("all", rows)]:
        if not g:
            continue
        k = sum(r["won"] for r in g)
        totals[label] = dict(
            n=len(g),
            wins=k,
            wilson95=interval(k, len(g)),
            medianSeconds=statistics.median(r["seconds"] for r in g),
            meanDps=statistics.mean(r["effectiveDps"] for r in g),
            medianRemaining=statistics.median(r["enemyRemaining"] for r in g),
            aliveTimeouts=sum(
                not r["won"]
                and max(r["receivedPartyHP"]) > 0
                and r["terminal"]["status"] == "failed"
                for r in g
            ),
        )
    return dict(
        log=path.name,
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        game=records[0]["gameBuild"],
        sources=records[0]["sources"],
        rows=rows,
        summary=totals,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--expected", type=int, default=30)
    p.add_argument("files", nargs="+", type=Path)
    a = p.parse_args()
    out = {f.stem: report(f, a.expected) for f in a.files}
    seed_lists = [[r["seed"] for r in exp["rows"]] for exp in out.values()]
    assert all(seeds == seed_lists[0] for seeds in seed_lists)
    a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
