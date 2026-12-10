"""Aggregate the declared cells without treating survival to the time limit as a win."""

import argparse
from collections import Counter
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from statistics import mean, median
from matrix_beidou import PLAN


def read(path):
    with gzip.open(path) as f:
        return [json.loads(l) for l in f]


def tag(i):
    return (
        1
        + int.from_bytes(
            hashlib.sha256(f"maple-boss-benchmark:{7244183 + i}".encode()).digest()[:8],
            "big",
        )
        % 2147483646
    )


def result(row):
    r = row["result"]
    s = r["terminalState"]
    assert s["status"] in ("clear", "failed")
    assert r["opening"]["bossHp"] == 317300
    outcome = (
        "win"
        if s["status"] == "clear"
        else "wipe"
        if s["returns"] > s["initialReturns"]
        else "timeout"
    )
    if outcome == "timeout":
        assert s["remaining"] == 0
    if outcome == "win":
        assert r["bossHp"] == 0
    damage = Counter()
    for e in r["damageEvents"]:
        assert e["target"] == 990002
        damage[e["actor"]] += e["amount"]
    assert sum(damage.values()) == 317300 - r["bossHp"]
    hurt = Counter()
    for e in r["hurtEvents"]:
        assert e["amount"] == 595
        hurt[e["actor"]] += 1
    return dict(
        seed=r["seed"],
        outcome=outcome,
        seconds=r["simulatedSeconds"],
        bossHP=r["bossHp"],
        dps=sum(damage.values()) / r["simulatedSeconds"],
        heroDamage=damage[1],
        allyDamage=damage[2],
        heroHit=hurt[1],
        allyHit=hurt[2],
        hurtSources=dict(
            Counter(e.get("sourceSkill", "unidentified") for e in r["hurtEvents"])
        ),
        lastObservedHurt=(
            r["hurtEvents"][-1]["sourceSkill"] if outcome == "wipe" else None
        ),
    )


def summarize(rows):
    n = len(rows)
    counts = Counter(r["outcome"] for r in rows)
    p = counts["win"] / n
    z = 1.959964
    d = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return dict(
        n=n,
        wins=counts["win"],
        wipes=counts["wipe"],
        timeouts=counts["timeout"],
        winRate=p,
        winWilson95=[max(0, mid - half), min(1, mid + half)],
        bossHP=mean(r["bossHP"] for r in rows),
        dps=mean(r["dps"] for r in rows),
        winSeconds=median(r["seconds"] for r in rows if r["outcome"] == "win")
        if counts["win"]
        else None,
        wipeSeconds=median(r["seconds"] for r in rows if r["outcome"] == "wipe")
        if counts["wipe"]
        else None,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("samples", "existing", "corrected_sol", "out"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    spec = importlib.util.spec_from_file_location(
        "corrected_simulation", a.corrected_sol / "simulate.py"
    )
    sim = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sim)
    rules = json.loads((a.corrected_sol / "results.json").read_bytes())["p2_rules"]
    existing = read(a.existing)
    assert len(existing) == 30
    grid = {}
    extra = {}
    gear_receipts = {}
    raw = []
    sources = {}

    def collect(skill, gear, party, extended=False):
        name = f"{skill}-{gear}-{party}" + ("-new" if extended else "")
        ids = (
            PLAN["independent_expert_ahead_seed_indices"]
            if extended
            else PLAN["grid_seed_indices"]
        )
        file = a.samples / (name + ".gz")
        if name == "expert-ahead-duo":
            replay = existing[ids[0] : ids[-1] + 1]
            file = a.existing
        else:
            replay = read(file)
        assert [x["seed"] for x in replay] == [tag(i) for i in ids]
        assert all(
            x["gameBuild"] == PLAN["stage"] and x["variant"] == "p2" for x in replay
        )
        sources[name] = hashlib.sha256(file.read_bytes()).hexdigest()
        actual = []
        for x in replay:
            assert x["result"]["gear"] == gear and x["result"]["skill"] == skill
            assert x["result"]["party"] == ("solo" if party == "solo" else "ayaka")
            u = x["setup"]
            r = x["result"]
            assert (
                r["decisionTicks"] == PLAN["policies"][skill]["decision"]
                and r["opening"]["heroHp"] == u["actors"][0][1]
            )
            assert r["opening"]["allyHp"] == (
                u["actors"][1][1] if party == "duo" else 0
            )
            if "verifiedActorStats" in u:
                expected = sim.party_for(58, gear, "duo", rules)
                for actor, model_actor in zip(
                    u["verifiedActorStats"], expected, strict=True
                ):
                    assert all(abs(v - model_actor[k]) < 1e-7 for k, v in actor.items())
                receipt = dict(
                    weapon=u["weapon"],
                    allyWeapon=u["allyWeapon"],
                    web=u["verifiedActorStats"],
                    solOriginal=u["solPredictedStats"],
                    solCorrected=[
                        {k: v[k] for k in u["verifiedActorStats"][i]}
                        for i, v in enumerate(expected)
                    ],
                    artifacts=u["artifacts"],
                )
                if gear in gear_receipts:
                    assert gear_receipts[gear] == receipt
                gear_receipts[gear] = receipt
            raw.append(dict(cell=name, source=file.name, trial=x))
            actual.append(result(x))
        return dict(summary=summarize(actual), runs=actual)

    for sk in PLAN["policies"]:
        for gear in PLAN["gear"]:
            for party in ("solo", "duo"):
                key = f"{sk}-{gear}-{party}"
                grid[key] = collect(sk, gear, party)
    for party in ("solo", "duo"):
        extra[party] = collect("expert", "ahead", party, True)
    prior = [result(x) for x in existing]
    cohorts = dict(
        hpSelection=summarize(prior[:10]),
        previouslyUnseen=summarize(prior[10:]),
        independent=extra["duo"]["summary"],
        distinctAfterSelection=summarize(prior[10:] + extra["duo"]["runs"]),
    )
    output = dict(
        originalModelCommit="3f2245b1",
        correctedModelCommit="a4c2b643",
        correctedModelFixturesSHA256=hashlib.sha256(
            (a.corrected_sol / "fixtures.json").read_bytes()
        ).hexdigest(),
        matrix=grid,
        independent=extra,
        gear=gear_receipts,
        expertDuoCohorts=cohorts,
        inputSHA256=sources,
    )
    (a.out / "results.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf8"
    )
    (a.out / "web-traces.jsonl.gz").write_bytes(
        gzip.compress(
            b"".join(
                (json.dumps(v, separators=(",", ":")) + "\n").encode() for v in raw
            ),
            mtime=0,
        )
    )


if __name__ == "__main__":
    main()
