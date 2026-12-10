"""Compare the same Beidou hard seeds with/without a living Ayaka at the start."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean


def traces(path):
    return [json.loads(line) for line in gzip.open(path)]


def side(r):
    r = r["result"]
    start = r["opening"]
    assert start["heroHp"] == 992 and start["bossHp"] == 500100
    hp = [start["heroHp"], start["allyHp"]]
    income = Counter()
    outgoing = Counter()
    for hit in r["hurtEvents"]:
        role = hit["actor"] - 1
        income[role] += 1
        hp[role] = max(0, hp[role] - hit["amount"])
    assert hp == r["actorHp"] and not r["terminalState"]["returns"]
    for event in r["damageEvents"]:
        assert event["target"] == 990002
        outgoing[event["actor"]] += event["amount"]
    assert sum(outgoing.values()) == 500100 - r["bossHp"]
    assert r["partnerControlledSamples"] == 0
    # Snapshots only cover first 1,800 ticks continuously. input at sample end
    # is what the server accepted since previous sample; verify position at end.
    samples = {x["tick"]: x for x in r["beidouSamples"] if x["tick"] <= 1800}
    selected = {}
    attack_off = set()
    danger = 0
    for tick, x in samples.items():
        if (
            not tick
            or x["phase"] not in ("tell", "strike")
            or not x["area"]
            or x["input"].get("attack") is not False
        ):
            continue
        attack_off.add(tick)
        box = x["area"]

        def inside(a):
            return (
                box["left"] <= a[0] <= box["right"] and a[1] > box["top"] and a[3] > 0
            )

        if not inside(x["actors"][0]) and inside(x["actors"][1]):
            selected[tick] = x
            danger += 6
    in_box = 0
    while_withheld = 0
    for event in r["damageEvents"]:
        if event["actor"] == 2:
            tick = round(event["at"] * 60)
            # Require a sampled ending tick inside the band, avoiding interpolation of actor positions.
            if ((tick + 5) // 6) * 6 in attack_off:
                while_withheld += event["amount"]
            if tick in selected:
                in_box += event["amount"]
    exposure = 0
    for x in r["beidouSamples"]:
        if not x["area"]:
            continue
        box = x["area"]

        def position_in(a):
            return box["left"] <= a[0] <= box["right"] and a[1] > box["top"]

        if not position_in(x["actors"][0]) and position_in(x["actors"][1]):
            exposure += sum(
                e["kind"] == "hurt" and e["actor"] == 2 and e["skill"] == "wake"
                for e in x["events"]
            )
    return dict(
        allyWakeHitsWhenHeroOutside=exposure,
        allyDamageWithHeroAttackOffDuringCueFirst30s=while_withheld,
        outcome="timeout"
        if r["terminalState"]["remaining"] == 0 and hp[0] > 0
        else r["outcome"],
        seconds=r["simulatedSeconds"],
        bossHP=r["bossHp"],
        travelerHP=hp[0],
        allyHP=hp[1],
        heroDmg=outgoing[1],
        allyDmg=outgoing[2],
        dps=sum(outgoing.values()) / r["simulatedSeconds"],
        heroHitsTaken=income[0],
        allyHitsTaken=income[1],
        survivingAllyControl=r["partnerControlledSamples"],
        seenSafeHeroExposedAllyTicksFirst30s=danger,
        exactSampleDamageByExposedAllyFirst30s=in_box,
        allyReaction=sum(
            e["amount"]
            for e in r["damageEvents"]
            if e["actor"] == 2 and e["skill"].startswith("reaction:")
        ),
        travelerReaction=sum(
            e["amount"]
            for e in r["damageEvents"]
            if e["actor"] == 1 and e["skill"].startswith("reaction:")
        ),
        allyFinalHitAt=max(
            (e["t"] for e in r["hurtEvents"] if e["actor"] == 2), default=None
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("solo", "duo", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    solo = traces(a.solo)
    duo = traces(a.duo)
    assert 5 <= len(solo) <= 10
    pairs = []
    for x, y in zip(solo, duo[: len(solo)], strict=True):
        assert (
            x["sources"] == y["sources"]
            and x["seed"] == y["seed"]
            and x["gameBuild"] == y["gameBuild"]
        )
        assert {k: v for k, v in x["setup"].items() if k != "openingPartyHP"} == y[
            "setup"
        ]
        assert (
            x["result"]["opening"]["allyHp"] == 0
            and y["result"]["opening"]["allyHp"] == 730
        )
        pairs.append(dict(seed=x["seed"], solo=side(x), duo=side(y)))
    result = dict(
        sources={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (a.solo, a.duo)
        },
        pairs=pairs,
    )
    for section in ("solo", "duo"):
        rows = [p[section] for p in pairs]
        result[section] = {
            k: mean(x[k] for x in rows if x[k] is not None)
            for k in rows[0]
            if k != "outcome" and any(x[k] is not None for x in rows)
        }
        result[section]["outcome"] = dict(Counter(x["outcome"] for x in rows))
    a.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
