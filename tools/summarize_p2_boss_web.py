"""Summarize P2 test runs using the frozen Sol cells and the Web battle event records."""

import argparse
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

BOSSES = {
    ("andrius", "regular"): ("weekly", "boss-29020101", "average", "standard"),
    ("andrius", "expert"): ("weekly", "boss-29020101", "skilled", "standard"),
    ("beidou-hard", "expert"): ("stygian", "beidou:hard", "skilled", "ahead"),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wilson(k, n):
    z = 1.95996398454
    p = k / n
    d = 1 + z * z / n
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [
        round(max(0, (p + z * z / (2 * n) - r) / d), 4),
        round(min(1, (p + z * z / (2 * n) + r) / d), 4),
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("sol", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--expected", type=int, default=30)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    model = json.loads((a.sol / "results.json").read_bytes())
    assert model["run_id"] == "beta-v1-9f4ba84e6978-seed20261210-r1000"
    target_rows = {r["id"]: r for r in model["bosses"]}
    facts = {}
    attempts = []
    sets = []
    sources = {}
    receipts = {}
    abilities = {}
    for (b, skill), (kind, ident, human, gear) in BOSSES.items():
        for variant, scenario in (("standard", "current"), ("p2", "P2")):
            file = a.data / f"{variant}-{b}-{skill}.jsonl.gz"
            with gzip.open(file, "rt", encoding="utf8") as stream:
                runs = [json.loads(s) for s in stream]
            key = f"{variant}/{b}/{skill}"
            assert len(runs) == a.expected and len({r["seed"] for r in runs}) == len(
                runs
            )
            assert all(
                (r["variant"], r["boss"], r["skill"]) == (variant, b, skill)
                for r in runs
            )
            assert all(
                r["setup"] == runs[0]["setup"]
                and r["sources"] == runs[0]["sources"]
                and not r["fullUiChrome"]
                for r in runs
            )
            sets.append({r["seed"] for r in runs})
            sources[key] = runs[0]["sources"]
            receipts[file.name] = sha(file.read_bytes())
            cell = target_rows[f"boss|{scenario}|{kind}|{ident}|{human}|{gear}|duo"]
            won = []
            times = []
            outcomes = Counter()
            last_hurt = Counter()
            dmg = Counter()
            hits = Counter()
            hurt = Counter()
            damage_in = Counter()
            phases = Counter()
            other_live = 0
            boss_left = []
            defaultdict(list)
            for row in runs:
                result = row["result"]
                sec = result["elapsedTicks"] / 60
                # The ordinary frame API marks an expired hard battle "failed".
                # The frame that still contains living actors and zero remaining time distinguishes it from a wipe.
                terminal = result["terminalState"]
                outcome = result["outcome"]
                if b == "beidou-hard" and (
                    terminal.get("remaining") == 0
                    and any(result["actorHp"])
                    and outcome == "loss"
                    and terminal["returns"] == terminal["initialReturns"]
                ):
                    outcome = "timeout"
                if outcome == "win":
                    won.append(sec)
                elif outcome == "loss":
                    h = result["hurtEvents"][-1] if result["hurtEvents"] else {}
                    last_hurt[
                        h.get("sourceSkill")
                        or h.get("confirmedEncounterEvent")
                        or ("observed/" + h.get("observedMove", "unknown"))
                    ] += 1
                times.append(sec)
                outcomes[outcome] += 1
                other_live += bool(result["partnerControlledSamples"])
                for v in {str(x[1]) for x in result["phases"]}:
                    phases[v] += 1
                for k, v in result["outgoing"].items():
                    dmg["/".join(k.split("/")[:2])] += v
                for k, v in result["outgoingHits"].items():
                    hits["/".join(k.split("/")[:2])] += v
                for h in result["hurtEvents"]:
                    k = f"{h['actor']}/" + (
                        h.get("sourceSkill")
                        or h.get("confirmedEncounterEvent")
                        or ("observed/" + h.get("observedMove", "unknown"))
                    )
                    hurt[k] += 1
                    damage_in[k] += h["amount"]
                boss_left.append(result["bossHp"])
                attempts.append(
                    {
                        "condition": key,
                        "seed": row["seed"],
                        "outcome": outcome,
                        "elapsed": sec,
                        "finalBossHP": result["bossHp"],
                        "actors": result["actorHp"],
                        "terminal": terminal,
                        "finalHurt": result["hurtEvents"][-1:] or None,
                        "companionControlledSamples": result[
                            "partnerControlledSamples"
                        ],
                        "framesSha": result["hpMoveTraceSha256"],
                    }
                )
            total = sum(times)
            n = len(times)
            facts[key] = {
                "n": n,
                "webWins": len(won),
                "webRate": round(len(won) / n, 4),
                "webWilson95": wilson(len(won), n),
                "webOutcome": dict(outcomes),
                "webWinMeanSeconds": round(mean(won), 3) if won else None,
                "webWinMedianSeconds": median(won) if won else None,
                "webAllMedianSeconds": median(times),
                "webLastHitsOnLoss": dict(last_hurt),
                "webFinalBossHpMedian": median(boss_left),
                "companionTookControlFights": other_live,
                "observedBossMoveFights": dict(sorted(phases.items())),
                "setup": runs[0]["setup"],
                "model": {
                    k: cell[k]
                    for k in (
                        "id",
                        "runs",
                        "win_rate",
                        "win_time_mean",
                        "win_time_p50",
                        "timeout_rate",
                        "death_causes",
                        "max_hit",
                        "limit",
                        "traveler_atk",
                        "traveler_hp",
                        "boss_hp",
                    )
                },
            }
            abilities[key] = {
                "outgoing": {
                    k: {
                        "damage": dmg[k],
                        "hits": hits[k],
                        "dps": round(dmg[k] / total, 4),
                    }
                    for k in sorted(dmg.keys() | hits.keys())
                },
                "incoming": {
                    k: {"hits": hurt[k], "damage": damage_in[k]} for k in sorted(hurt)
                },
            }
    assert all(seedset == sets[0] for seedset in sets)
    for file, value in [
        ("cells.json", facts),
        ("skill-damage.json", abilities),
        (
            "receipts.json",
            {
                "archives": receipts,
                "sources": sources,
                "modelSha256": sha((a.sol / "results.json").read_bytes()),
                "proposalsSha256": sha((a.sol / "proposed-values.json").read_bytes()),
            },
        ),
    ]:
        (a.out / file).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    (a.out / "trials.json.gz").write_bytes(
        gzip.compress(
            json.dumps(attempts, ensure_ascii=False, separators=(",", ":")).encode(),
            mtime=0,
        )
    )


if __name__ == "__main__":
    main()
