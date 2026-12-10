"""Aggregate matched Web runs with per-cell intervals and explicit observed/unattributed damage."""

import argparse
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from itertools import groupby, islice
from pathlib import Path
from statistics import median

from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[1]


def save(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
    )


def compressed(path, value):
    raw = (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode(
        "utf8"
    )
    path.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))


def wilson(k, n):
    z = 1.95996398454
    p = k / n
    d = 1 + z * z / n
    radius = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [
        round(max(0, (p + z * z / (2 * n) - radius) / d), 5),
        round(min(1, (p + z * z / (2 * n) + radius) / d), 5),
    ]


def paired_interval(gain, loss, n):
    # Two simultaneous binomial intervals bound the gain and loss probabilities.
    def limits(k):
        return (
            0 if not k else beta.ppf(0.0125, k, n - k + 1),
            1 if k == n else beta.ppf(0.9875, k + 1, n - k),
        )

    a, b = limits(gain)
    c, d = limits(loss)
    return [round(max(-1, a - d), 5), round(min(1, b - c), 5)]


def cause(a):
    if a["outcome"] != "loss":
        return None
    c = a["deathCause"] or {}
    h = c.get("lastObservedHurt") or {}
    return {
        "reason": c.get("reason", "direct-hurt" if "amount" in c else "unknown"),
        "lastHurtSkill": c.get("sourceSkill", h.get("sourceSkill")),
        "lastHurtActor": c.get("actor", h.get("actor")),
    }


def source_hit(h):
    if h.get("sourceSkill"):
        return "skill/" + str(h["sourceSkill"])
    if h.get("confirmedEncounterEvent"):
        return "event/" + h["confirmedEncounterEvent"]
    return "observed/" + h["observedMove"]


def summarize(rows, *, independent_seeds=True):
    n = len(rows)
    data = {}
    for stage in ["before", "after"]:
        attempts = [r[stage]["attempt"] for r in rows]
        wins = [a["elapsedTicks"] / 60 for a in attempts if a["outcome"] == "win"]
        elapsed = sum(a["elapsedTicks"] for a in attempts) / 60
        hp = Counter()
        hits = Counter()
        dmg = Counter()
        hurt = Counter()
        incoming = Counter()
        moves = Counter()
        seen_moves = Counter()
        seen_phases = Counter()
        damage_in_move = Counter()
        for a in attempts:
            seen_moves.update({str(move) for _, move, _ in a["phases"]})
            seen_phases.update({str(phase) for _, _, phase in a["phases"]})
            for key, v in a["outgoing"].items():
                dmg["/".join(key.split("/")[:2])] += v
            for key, v in a["outgoingHits"].items():
                hits["/".join(key.split("/")[:2])] += v
            for h in a["hurtEvents"]:
                who = str(h["actor"]) + "/" + source_hit(h)
                hurt[who] += 1
                incoming[who] += h["amount"]
            for move, detail in a["moves"].items():
                moves[move] += detail["ticks"]
                damage_in_move[move] += detail["heroDamage"] + detail["allyDamage"]
            if c := cause(a):
                hp[json.dumps(c, sort_keys=True)] += 1
        outcome = Counter(a["outcome"] for a in attempts)
        data[stage] = {
            "n": n,
            "outcomes": dict(outcome),
            "winRate": len(wins) / n,
            "winWilson95": wilson(len(wins), n),
            "winMedianSeconds": round(median(wins), 3) if wins else None,
            "allMedianSeconds": round(
                median(a["elapsedTicks"] / 60 for a in attempts), 3
            ),
            "simSeconds": round(elapsed, 3),
            "deathEvidence": [dict(**json.loads(k), count=v) for k, v in hp.items()],
            "skills": {
                k: {
                    "damage": dmg[k],
                    "hits": hits[k],
                    "dps": round(dmg[k] / elapsed, 3),
                }
                for k in sorted(dmg.keys() | hits.keys())
            },
            "incoming": {
                k: {"hits": hurt[k], "damage": incoming[k]} for k in sorted(hurt)
            },
            "observedBossMoves": {
                k: {
                    "sampledFights": seen_moves[k],
                    "ticks": ticks,
                    "partyDamage": damage_in_move[k],
                    "partyDpsWhileObserved": round(damage_in_move[k] * 60 / ticks, 3)
                    if ticks
                    else None,
                }
                for k, ticks in sorted(moves.items())
            },
            "observedPhaseFights": dict(sorted(seen_phases.items())),
        }
    gain = loss = 0
    times = []
    changedMoves = 0
    extra = []
    steered = 0
    shorter = 0
    for r in rows:
        a, b = r["before"]["attempt"], r["after"]["attempt"]
        old = a["outcome"] == "win"
        new = b["outcome"] == "win"
        gain += new and not old
        loss += old and not new
        if new and old:
            times.append((b["elapsedTicks"] - a["elapsedTicks"]) / 60)
        changedMoves += a["moves"] != b["moves"]
        extra.append(r["after"]["extensionTicks"])
        steered += bool(r["after"]["redirected"])
        shorter += r["after"]["requests"] < r["before"]["requests"]
    data["paired"] = {
        "gainedWins": gain,
        "lostWins": loss,
        "winRateChange95": paired_interval(gain, loss, n),
        "bothWinN": len(times),
        "winningTimeDeltaMedianSeconds": round(median(times), 3) if times else None,
        "winningTimeDeltaRangeSeconds": [round(min(times), 3), round(max(times), 3)]
        if times
        else None,
        "changedMoveSummaries": changedMoves,
        "candidateProposedDifferentInputRuns": steered,
        "newEndedEarlier": shorter,
        "neededPostTerminalInputs": sum(bool(t) for t in extra),
        "longestExtensionTicks": max(extra),
    }
    if not independent_seeds:
        for stage in ("before", "after"):
            data[stage].pop("winWilson95")
        data["paired"].pop("winRateChange95")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--expected", type=int, default=1280)
    p.add_argument(
        "--trace-dir",
        type=Path,
        help="Optional second run of every archived defeat with frame/event witnesses",
    )
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    loads = {}
    receipts = []
    for stage in ("r473", "r496"):
        collected = {}
        for f in sorted(args.data.glob(stage + "-*.ndjson.gz")):
            count = 0
            with gzip.open(f, "rt", encoding="utf8") as st:
                for line in st:
                    row = json.loads(line)
                    idx = row["index"]
                    assert idx not in collected
                    collected[idx] = row
                    count += 1
            receipts.append(
                {
                    "file": f.name,
                    "rows": count,
                    "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                }
            )
        loads[stage] = collected
    assert (
        set(loads["r473"]) == set(loads["r496"]) and len(loads["r473"]) == args.expected
    )
    cells = defaultdict(list)
    bosses = defaultdict(list)
    trials = []
    tapes = {}
    seen = set()

    def compressed_sha(tape):
        return hashlib.sha256(
            json.dumps(tape, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    for idx, old in sorted(loads["r473"].items()):
        new = loads["r496"][idx]
        a, b = old["attempt"], new["attempt"]
        cell = (a["kind"], a["bossId"], a["skill"], a["gear"], a["party"])
        ident = (*cell, a["seed"])
        assert ident not in seen
        seen.add(ident)

        def expand(tape):
            for n, *v in tape:
                for _ in range(n):
                    yield v

        assert all(x == y for x, y in zip(expand(old["tape"]), expand(new["tape"])))
        assert old["requests"] == sum(x[0] for x in old["tape"]) and new[
            "requests"
        ] == sum(x[0] for x in new["tape"])
        assert all(
            a[k] == b[k] for k in ("bossId", "skill", "gear", "party", "seed", "setup")
        )
        tail = []
        if new["requests"] > old["requests"]:
            for command, group in groupby(
                islice(expand(new["tape"]), old["requests"], None)
            ):
                tail.append([sum(1 for _ in group), *command])
        tapes[idx] = {
            "original": old["tape"],
            "candidateFrames": new["requests"],
            "afterOldTerminal": tail,
        }
        pair = {"before": old, "after": new}
        cells[cell].append(pair)
        bosses[cell[:2]].append(pair)
        trials.append(
            [
                idx,
                *ident,
                a["outcome"],
                b["outcome"],
                a["elapsedTicks"],
                b["elapsedTicks"],
                a["deathCause"],
                b["deathCause"],
                a["actorHp"],
                b["actorHp"],
                a["bossHp"],
                b["bossHp"],
                old["requests"],
                new["requests"],
                new["redirected"],
                new["extensionTicks"],
                compressed_sha(old["tape"]),
                compressed_sha(new["tape"]),
            ]
        )
    save(
        args.out / "cells.json",
        {"/".join(k): summarize(v) for k, v in sorted(cells.items())},
    )
    save(
        args.out / "bosses.json",
        {
            "/".join(k): summarize(v, independent_seeds=False)
            for k, v in sorted(bosses.items())
        },
    )
    compressed(
        args.out / "inputs.json.gz",
        {
            "format": "Each row is [repeatCount,steps,input,actions]. Each key is the trial index.",
            "rows": tapes,
        },
    )
    compressed(
        args.out / "trials.json.gz",
        {
            "columns": [
                "index",
                "kind",
                "bossId",
                "skill",
                "gear",
                "party",
                "seed",
                "oldOutcome",
                "newOutcome",
                "oldTicks",
                "newTicks",
                "oldDeath",
                "newDeath",
                "oldActorHP",
                "newActorHP",
                "oldBossHP",
                "newBossHP",
                "oldRequests",
                "newRequests",
                "redirectedRequests",
                "extensionTicks",
                "oldTapeSHA256",
                "newTapeSHA256",
            ],
            "rows": trials,
        },
    )
    if args.trace_dir:
        defeats = {
            i for i, row in loads["r473"].items() if row["attempt"]["outcome"] == "loss"
        }
        witnesses = {}
        for stage in ("r473", "r496"):
            with gzip.open(
                args.trace_dir / f"{stage}-00.ndjson.gz", "rt", encoding="utf8"
            ) as stream:
                traces = {row["index"]: row for row in map(json.loads, stream)}
            assert traces.keys() == defeats
            witnesses[stage] = []
            for i, row in sorted(traces.items()):
                measured = loads[stage][i]
                a = row["attempt"]
                for field in (
                    "outcome",
                    "elapsedTicks",
                    "hurtEvents",
                    "actorHp",
                    "deathCause",
                ):
                    assert a[field] == measured["attempt"][field]
                assert row["tape"] == measured["tape"]
                assert len(row["returnEvidence"]) == 1
                witnesses[stage].append(
                    {
                        "index": i,
                        "seed": a["seed"],
                        "terminal": a["terminalEvents"],
                        "lastHurt": a["hurtEvents"][-1],
                        "returnFrame": row["returnEvidence"][0],
                    }
                )
        save(args.out / "loss-events.json", witnesses)
    save(args.out / "receipts.json", receipts)
    print(len(trials), len(cells), len(bosses))


if __name__ == "__main__":
    main()
