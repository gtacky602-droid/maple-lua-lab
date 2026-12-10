"""Summarize actual actor damage by phase, skill, and the controller that issued inputs."""

import argparse, gzip, json, statistics
from collections import Counter
from pathlib import Path
from report_p2_policy_trials import report


def outcomes(path):
    def key(ev):
        return ev.get("sourceSkill") or ev.get("observedMove") or "unknown"

    source = report(path, 30)
    with gzip.open(path, "rt", encoding="utf8") as f:
        rows = [json.loads(x)["result"] for x in f]
    incoming = Counter()
    hits = Counter()
    damage = Counter()
    final = Counter()
    first_phase = 0
    for r in rows:
        if any(p[1] == "WA06" for p in r["phases"]):
            first_phase += 1
        for e in r["hurtEvents"]:
            move = f"{e['actor']}/{key(e)}"
            incoming[move] += e["amount"]
            hits[move] += 1
        for move, value in r["outgoing"].items():
            damage[move] += value
        final[key(r["deathCause"]["lastObservedHurt"])] += 1
    source.update(
        incoming=incoming,
        hits=hits,
        outgoing=damage,
        final=final,
        reachedInterlude=first_phase,
        meanDps=statistics.mean(r["effectiveDps"] for r in source["rows"]),
        bossHPRange=[min(r["bossHp"] for r in rows), max(r["bossHp"] for r in rows)],
    )
    return source


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stock", type=Path)
    p.add_argument("floor", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    data = {k: outcomes(path) for k, path in [("stock", a.stock), ("floor", a.floor)]}
    assert [r["seed"] for r in data["stock"]["rows"]] == [
        r["seed"] for r in data["floor"]["rows"]
    ]
    a.out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
