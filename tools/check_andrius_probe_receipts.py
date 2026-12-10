"""Check per-pulse HP and outcome against sealed Web trials, keeping fitting and evaluation separate."""

import argparse
import gzip
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    for key in ("probe", "formal", "out"):
        ap.add_argument(key, type=Path)
    a = ap.parse_args()
    proof = {}
    for skill in ("regular", "expert"):
        raw = a.formal / f"p2-andrius-{skill}.jsonl.gz"
        with gzip.open(raw, "rt", encoding="utf8") as f:
            formal = [json.loads(l) for l in f]
        by_seed = {r["seed"]: r["result"] for r in formal}
        partitions = {}
        for tag, name in (("fit", "0-3"), ("evaluation", "20-2")):
            records = json.loads((a.probe / f"{skill}-{name}.json").read_bytes())
            overall = Counter()
            by_pulse = {}
            cues = {}
            for row in records:
                s = row["sensors"]
                ref = by_seed[row["seed"]]
                assert (
                    s["ticks"] == row["elapsedTicks"] == ref["elapsedTicks"]
                    and row["matchedFormal"]
                )
                assert (
                    sum(v.get("hpLost", 0) for v in s["pulses"].values())
                    == 145700 - ref["bossHp"]
                )
                for name, stats in s["pulses"].items():
                    assert stats["pulses"] == sum(
                        stats.get(t, 0)
                        for t in ("immune", "noContact", "damage", "untargetable")
                    )
                    by_pulse.setdefault(name, Counter()).update(stats)
                for m in s["moves"].values():
                    overall.update(m)
                for name, stats in s["frameCues"].items():
                    cues.setdefault(name, Counter()).update(stats)
            partitions[tag] = {
                "seeds": [r["seed"] for r in records],
                "allMatchFormal": True,
                "frameCounts": overall,
                "pulses": by_pulse,
                "renderedFrameSamples": cues,
            }
        proof[skill] = {
            "formalSha256": sha256(raw.read_bytes()).hexdigest(),
            "formalCount": len(formal),
            "sourceFingerprint": formal[0]["sources"],
            "groups": partitions,
        }
    a.out.write_text(
        json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
