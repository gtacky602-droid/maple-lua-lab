"""Reconcile the four paired Tide Surveyor headless runs with the timing-adjusted model."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean, median


def summarize(path, skill, variant):
    with gzip.open(path, "rt", encoding="utf8") as stream:
        rows = [json.loads(line) for line in stream]
    seeds = [r["seed"] for r in rows]
    assert len(rows) == len(set(seeds)) == 30
    assert all((r["boss"], r["skill"], r["variant"]) == ("tide-surveyor", skill, variant) for r in rows)
    results = [r["result"] for r in rows]
    assert all(r["opening"]["node"] == "tide-calibration-hall" and r["opening"]["level"] == 30 for r in results)
    initial_hp = set(r["opening"]["bossHp"] for r in results)
    assert initial_hp == ({233200} if variant == "p2" else {650})
    victories = [r["elapsedTicks"] / 60 for r in results if r["outcome"] == "win"]
    last_sources = Counter()
    actor_damage = Counter()
    incoming = Counter()
    for r in results:
        if r["outcome"] == "loss":
            last = r["deathCause"]["lastObservedHurt"]
            last_sources[last.get("sourceSkill", last["observedMove"])] += 1
        for group, value in r["outgoing"].items():
            actor_damage[group.split("/")[0]] += value
        for hit in r["hurtEvents"]:
            incoming[hit.get("sourceSkill", hit["observedMove"])] += hit["amount"]
    return seeds, {
        "outcomes": dict(Counter(r["outcome"] for r in results)),
        "meanWinSeconds": round(mean(victories), 3) if victories else None,
        "medianTerminalSeconds": median(r["elapsedTicks"] / 60 for r in results),
        "medianBossHpRemaining": median(r["bossHp"] for r in results),
        "openingHp": {k: results[0]["opening"][k] for k in ("heroHp", "allyHp", "bossHp")},
        "outgoingDamageEventsByActor": dict(actor_damage),
        "receivedDamageBySkill": dict(incoming), "finalHit": dict(last_sources),
        "gameCommit": rows[0]["gameBuild"], "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    parent = args.directory.parent
    revisions = json.loads((parent / "weekly-revision-replay.json").read_bytes())["replayed"]
    results = {}
    common = None
    for skill, model_skill in (("regular", "average"), ("expert", "skilled")):
        cell, = (r for r in revisions if (r["skill"], r["gear"], r["party"]) == (model_skill, "standard", "duo"))
        results[skill] = {"modelP2": {"original": cell["original"], "currentTiming": cell["updated"]}}
        for variant in ("standard", "p2"):
            seeds, data = summarize(args.directory / f"surveyor-{variant}-{skill}.jsonl.gz", skill, variant)
            assert common is None or common == seeds
            common = seeds
            results[skill][variant] = data
    report = {"pairedSeeds": common, "comparison": results}
    (args.directory / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    for key, data in results.items():
        for variant in ("standard", "p2"):
            print(key, variant, {k: data[variant][k] for k in ("outcomes", "meanWinSeconds", "medianTerminalSeconds", "medianBossHpRemaining", "finalHit")})


if __name__ == "__main__":
    main()
