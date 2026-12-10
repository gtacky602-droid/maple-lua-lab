"""Pair full Web fights by build-independent inputs and summarize their outcomes."""

import argparse
import hashlib
import json
from collections import defaultdict, Counter
from pathlib import Path
from statistics import median
from shutil import copyfile

KEYS = ("mode", "skill", "gear", "party", "reaction", "delay", "seed")
FOCUS = {"normal": ("regular", "current"), "extreme": ("expert", "advanced")}


def summarize(work, out, archive):
    out.mkdir(parents=True, exist_ok=True)
    archive.mkdir(parents=True, exist_ok=True)
    pairs = defaultdict(dict)
    sources = {}
    for batch, n in (("full", 60), ("grid", 96)):
        for edition in ("before", "after"):
            for mode in FOCUS:
                name = f"{batch}-{edition}-{mode}.ndjson"
                file = work / f"r471-{batch}" / f"{edition}-{mode}" / "attempts.ndjson"
                copyfile(file, archive / name)
                raw = file.read_bytes()
                lines = raw.splitlines()
                assert len(lines) == n
                sources[name] = dict(sha256=hashlib.sha256(raw).hexdigest(), attempts=n)
                for line in lines:
                    row = json.loads(line)
                    key = tuple(row[k] for k in KEYS)
                    assert edition not in pairs[key] and row["mode"] == mode
                    delivered = [
                        v
                        for v in row["firstCastResponses"]
                        if v["deliveredAt"] is not None
                    ]
                    assert all(
                        v["deliveredAt"] - v["observedAt"]
                        == row["reaction"] + row["delay"]
                        for v in delivered
                    )
                    pairs[key][edition] = {
                        k: row[k]
                        for k in (
                            "outcome",
                            "ticks",
                            "simulatedSeconds",
                            "deathCause",
                            "bossHp",
                            "actorHp",
                        )
                    }
                    pairs[key][edition].update(
                        responses=len(delivered), cues=len(row["firstCastResponses"])
                    )
                    sources[name].update(runtime=row["build"], driver=row["driver"])
    assert len(pairs) == 312 and len({s["driver"] for s in sources.values()}) == 1
    cells = defaultdict(list)
    cohorts = defaultdict(list)
    with (out / "web-pairs.jsonl").open("w", encoding="utf8") as f:
        for key, pair in sorted(pairs.items()):
            assert set(pair) == {"before", "after"}
            f.write(
                json.dumps(dict(**dict(zip(KEYS, key)), **pair), separators=(",", ":"))
                + "\n"
            )
            cells[key[:-1]].append(pair)
            cohorts[(key[0], "all")].append(pair)
            if key[1:3] == FOCUS[key[0]]:
                cohorts[(key[0], "focus")].append(pair)
    assert len(cells) == 216

    def sample(rows):
        result = {"pairedSeeds": len(rows)}
        for edition in ("before", "after"):
            samples = [row[edition] for row in rows]
            result[edition] = dict(
                outcomes=dict(Counter(s["outcome"] for s in samples)),
                medianSeconds=round(median(s["simulatedSeconds"] for s in samples), 3),
            )
        return result

    summary = dict(
        attempts=2 * len(pairs),
        simulationHz=60,
        focus=FOCUS,
        levels=dict(normal=112, extreme=188),
        focusSeeds=5,
        otherCellsSeeds=1,
        sources=sources,
        cohorts=[
            dict(mode=mode, group=group, **sample(rows))
            for (mode, group), rows in sorted(cohorts.items())
        ],
        cells=[
            dict(**dict(zip(KEYS, key)), **sample(rows))
            for key, rows in sorted(cells.items())
        ],
    )
    (out / "web-summary.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf8"
    )
    print(json.dumps(summary["cohorts"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("work", "out", "archive"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    summarize(args.work, args.out, args.archive)
