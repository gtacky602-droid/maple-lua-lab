"""Save the observation that preceded each hit and the exact inputs in that window."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

data, out = map(Path, sys.argv[1:3])
out.mkdir(parents=True, exist_ok=True)
rows = {}


def load(path):
    with gzip.open(path, encoding="utf8", mode="rt") as f:
        return [json.loads(s) for s in f]


def save(name, value):
    (out / name).write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


for name in ("stock", "wait-walk", "bait-jump"):
    samples = load(data / "probes" / (name + ".gz"))
    rows[name] = []
    for row in samples:
        r = row["result"]
        timeline = r["beidouSamples"]
        hits = []
        for impact in r["hurtEvents"][:3]:
            hit = next(
                f
                for f in timeline
                if any(
                    e["kind"] == "hurt"
                    and e["actor"] == impact["actor"]
                    and e["t"] == impact["t"]
                    for e in f["events"]
                )
            )
            first = hit["firstSeen"]
            frames = [
                f
                for f in timeline
                if first is not None and first <= f["tick"] <= hit["tick"]
            ]
            changes = []
            for f in frames:
                inputs = [f["input"], f["actions"]]
                if not changes or changes[-1]["inputs"] != inputs:
                    changes.append({"tickEnding": f["tick"], "inputs": inputs})
            hits.append(
                {
                    "skill": impact["sourceSkill"],
                    "target": impact["actor"],
                    "amount": impact["amount"],
                    "firstObservedTick": first,
                    "eventGameTick": round(impact["t"] * 60),
                    "receivedWithinFrameEndingAt": hit["tick"],
                    "completeSixTickWindow": bool(
                        frames
                        and frames[0]["tick"] == first
                        and len(frames) == (hit["tick"] - first) // 6 + 1
                    ),
                    "area": hit.get("area"),
                    "afterActorsXYDirHP": hit["actors"],
                    "inputChanges": changes,
                }
            )
        rows[name].append(
            {
                "seed": row["seed"],
                "endSeconds": r["elapsedTicks"] / 60,
                "terminal": r["terminalState"],
                "actors": r["actorHp"],
                "bossHp": r["bossHp"],
                "damage": sum(r["outgoing"].values()),
                "allHits": dict(
                    Counter(
                        str(h["actor"]) + "/" + h["sourceSkill"]
                        for h in r["hurtEvents"]
                    )
                ),
                "firstThreeReceived": hits,
            }
        )
save("beidou-probes.json", rows)
compressed = {}
for name in ("stock", "wait-walk", "bait-jump"):
    records = load(data / "probes" / (name + ".gz"))
    compressed[name] = [
        {
            "seed": x["seed"],
            "policy": x["sources"]["policy/web_boss_driver.js"],
            "samples": x["result"]["beidouSamples"],
            "terminalStatus": x["result"]["terminalState"],
        }
        for x in records
    ]
(out / "beidou-cue-inputs.json.gz").write_bytes(
    gzip.compress(
        json.dumps(compressed, ensure_ascii=False, separators=(",", ":")).encode(),
        mtime=0,
    )
)
parity = {}
for boss, skill in (("andrius", "regular"), ("beidou-hard", "expert")):
    normal = load(data / f"p2-{boss}-{skill}.jsonl.gz")[0]
    ui = load(data / "probes" / f"fullui-{boss}.gz")[0]
    assert normal["seed"] == ui["seed"] and normal["setup"] == ui["setup"]
    for source in (normal, ui):
        for key in ("keys", "bossKeys"):
            source["result"]["opening"][key].sort()
    assert normal["result"] == ui["result"]
    parity[boss] = {
        "seed": ui["seed"],
        "ticks": ui["result"]["elapsedTicks"],
        "equalFields": sorted(ui["result"]),
        "bothFrameTraceSha": ui["result"]["hpMoveTraceSha256"],
    }
save("ui-parity.json", parity)
