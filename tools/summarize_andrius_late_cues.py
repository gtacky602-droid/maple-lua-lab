"""Compare original and two-move proposal with the same static P2 Web Lua fixtures."""
import argparse
import gzip
import json
from itertools import product
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
p.add_argument("out", type=Path)
args = p.parse_args()
args.out.mkdir(parents=True, exist_ok=True)
table, corpus, controls = {}, [], {}
for name in ["original-0", "original-5", "proposal-0", "proposal-5", "one-later"]:
    rows = json.loads((args.source / f"result-{name}.json").read_text())
    assert len(rows) == 140
    table[name] = {}
    for r in rows:
        corpus.append({"case": name, **r})
        k = (r["id"], r["x"], r["platform"])
        if r["still"]:
            assert r["hits"]
            expected = [(h["frame"], h["damage"], h["x"], h["y"]) for h in r["hits"]]
            assert controls.setdefault(k, expected) == expected
        else:
            assert r["decision"] == r["cue"] + r["reaction"] + r["delay"] + r["sampleLag"]
            assert r["input"] >= r["decision"]
            if r.get("drop"):
                assert r["drop"] >= r["boltNear"] + r["reaction"] + r["delay"] + r["sampleLag"]
    for ident, re, lag in product(["WA08", "WA09"], [15, 24], [0, 15, 30]):
        g = [r for r in rows if r["id"] == ident and r["reaction"] == re and r["delay"] == lag]
        assert len(g) == 10
        table[name][f"{ident}/{re}+{lag}"] = {
            "noDamage": sum(not r["hits"] for r in g),
            "trials": len(g),
            "minimumFirstInputToStationaryHitTicks": min(r["leadAfterInput"] for r in g),
            "minimumDecisionToStationaryHitTicks": min(r["idleHit"]-r["decision"] for r in g),
            "hitPositions": [[r["x"], "platform" if r["platform"] else "floor"] for r in g if r["hits"]],
        }
        if name.startswith("proposal"):
            assert table[name][f"{ident}/{re}+{lag}"]["noDamage"] == 10
(args.out/"summary.json").write_text(json.dumps(table, indent=2)+"\n", encoding="utf8")
with (args.out/"trials.jsonl.gz").open("wb") as raw:
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as z:
        for r in corpus:
            z.write((json.dumps(r, sort_keys=True, separators=(",", ":"))+"\n").encode())
print(f"{len(controls)} matching positive control fixtures, {len(corpus)} rows")
