"""Verify the Sol P2 matrix and retain the original Stygian frame logs."""
import argparse
import csv
import gzip
import hashlib
import json
import statistics
import zipfile
from collections import defaultdict
from pathlib import Path

parser = argparse.ArgumentParser()
for arg in ("reference", "fresh", "former", "output"):
    parser.add_argument(arg, type=Path)
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
with args.reference.open(encoding="utf-8-sig") as f:
    rows = [r for r in csv.DictReader(f) if r["variant"] == "p2" and r["p2ValuesAvailable"] == "True"]
keys = [(r["boss"], r["mode"], r["gear"], r["skill"], r["party"]) for r in rows]
assert len(set(keys)) == len(rows) == 270 and all(int(r["attempts"]) for r in rows)
with (args.output/"all-270-cells.csv").open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
totals = {k: sum(int(r[k]) for r in rows) for k in ("attempts","wins","losses","gameTimeouts","observationCensored","unresolved")}
totals["decidedCells"] = sum(any(int(r[k]) for k in ("wins","losses","gameTimeouts")) for r in rows)
modes = defaultdict(list)
logs = sorted(args.fresh.glob("*/*.json.gz"))
assert len(logs) == 89
with zipfile.ZipFile(args.output/"new-trials.zip", "w") as archive:
    for path in logs:
        raw = path.read_bytes()
        name = path.relative_to(args.fresh).as_posix()
        rec = json.loads(gzip.decompress(raw))
        assert rec["sourceSha256"] and rec["driverSha256"]
        archive.writestr(zipfile.ZipInfo(name), raw)
        modes[path.parent.name].append((rec, name, hashlib.sha256(raw).hexdigest()))
former = args.former.read_bytes()
former_hash = hashlib.sha256(former).hexdigest()
old = [json.loads(line) for line in gzip.decompress(former).splitlines() if line]
assert len(old) == len({r["result"]["seed"] for r in old}) == 30
for rec in old:
    assert rec["setup"]["bossHp"] == 500100 and rec["setup"]["mode"] == "hard"
    modes["beidou-hard"].append((rec, args.former.name, former_hash))
summary, trials = {}, []
for group, records in sorted(modes.items()):
    boss, mode = group.split("-")
    cells = [r for r in rows if (r["boss"],r["mode"]) == (boss,mode)]
    assert len(cells) == 18 and len(records) == sum(int(r["attempts"]) for r in cells)
    seconds = []
    for rec, name, digest in records:
        r, setup = rec["result"], rec["setup"]
        assert setup["mode"] == mode and r["bossId"] == boss and r["opening"]["bossHp"] == setup["bossHp"]
        assert r["outcome"] == "loss" and (max(r["actorHp"]) == 0 or r["terminalState"]["returns"] > r["terminalState"]["initialReturns"])
        seconds.append(r["elapsedTicks"]/60)
        trials.append(dict(boss=boss, mode=mode, file=name, sha256=digest, seed=r["seed"], gear=r["gear"], skill=r["skill"], party=r["party"],
                           bossHp=setup["bossHp"], endBossHp=r["bossHp"], endActorHp=r["actorHp"], terminal=r["terminalState"], seconds=seconds[-1],
                           death=r["deathCause"], lastPhase=r["phases"][-1:] if isinstance(r["phases"],list) else r["terminalState"].get("phase")))
    summary[group]=dict(level=setup["level"], hp=setup["bossHp"], cells=len(cells), defeats=len(records), minSeconds=min(seconds), medianSeconds=statistics.median(seconds), maxSeconds=max(seconds))
for name, value in [("summary",dict(allP2=totals,modes=summary)),("trials",trials)]:
    (args.output/(name+".json")).write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(totals, summary)
