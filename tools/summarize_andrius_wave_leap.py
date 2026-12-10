"""Bundle public input trials, positive/negative controls, timing and independent seeds."""
import argparse
import gzip
import json
from itertools import product
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("source", type=Path)
p.add_argument("out", type=Path)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
summary = {"through": [], "moves": {}}
packed = []
controls = {}
for name in ["base", "20", "26", "27", "28", "29", "30", "31"]:
    filename = {"20": "early", "26": "latest"}.get(name, name)
    group = json.loads((a.source / f"route-{filename}.json").read_text())
    for row in group:
        packed.append({"case": name, **row})
        if row["route"] == "still":
            k = (row["move"], row["x"], row["high"])
            assert controls.setdefault(k, row["hits"]) == row["hits"]
    results = {}
    for move, reaction, lag, sample in product(["WA07", "WA03"], [15,24], [0,15,30], [0,5]):
        rows = [r for r in group if r["move"]==move and r["reaction"]==reaction and r["lag"]==lag and r["sample"]==sample and "lead" in r]
        choices = {r["x"]:[] for r in rows}
        for r in rows:
            if not r["hits"]:
                choices[r["x"]].append(r["route"])
        results[f"{move}/{reaction}+{lag}+{sample}"] = {
            "stationaryHitPositions":len(choices),
            "minInputLead":min(r["lead"] for r in rows),
            "availableRoutesByPosition":choices,
            "noTestedRoute":[x for x,v in choices.items() if not v],
        }
    summary["moves"][name] = results
for pattern in ["old-policy-*.json","dev-*.json","holdout-*.json"]:
    for f in sorted(a.source.glob(pattern)):
        row=json.loads(f.read_text())
        packed.append({"case":f.stem, **row})
        summary["through"].append({
            "file":f.name,"seedIndex":row["index"],"seed":row["seed"],"lag":row["lagTicks"],
            "reaction":row.get("reactionTicks"),"defence":row["policy"],"adjusted":row["candidateCues"],
            "result":row["end"],"seconds":row["ticks"]/60,"remaining":row["remaining"],
            "damageReceived":row["taken"],"occupancy":row["heights"],"dps":row["dps"],
        })
(a.out/"summary.json").write_text(json.dumps(summary, ensure_ascii=False, separators=(",",":"))+"\n",encoding="utf8")
with (a.out/"observations.jsonl.gz").open("wb") as raw:
    with gzip.GzipFile(filename="",fileobj=raw,mode="wb",mtime=0) as z:
        for r in packed:
            z.write((json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode())
print("stationary controls:",len(controls),"total rows:",len(packed))
