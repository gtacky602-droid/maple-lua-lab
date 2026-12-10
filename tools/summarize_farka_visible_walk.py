"""Summarize the first visible FK01 warning and the recorded end of each fight."""
import argparse
import csv
import gzip
import hashlib
import json
import zipfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("source",type=Path)
parser.add_argument("baseline",type=Path)
parser.add_argument("out",type=Path)
args=parser.parse_args()
args.out.mkdir(parents=True,exist_ok=True)
sources=[(f.parent.name,f) for f in sorted(args.source.glob("*/*.json.gz"))]
sources.append(("matrix-control",args.baseline))
rows=[]
with zipfile.ZipFile(args.out/"trials.zip","w") as archive:
    for label,file in sources:
        raw=file.read_bytes()
        archive.writestr(zipfile.ZipInfo(label+".json.gz"),raw)
        data=json.loads(gzip.decompress(raw))
        r=data["result"]
        assert r["bossId"]=="farka" and data["setup"]["mode"]=="hard" and r["opening"]["bossHp"]==259700
        first=next(iter(r.get("responseLog",[])),{})
        term=r["terminalState"]
        if term["returns"]>term["initialReturns"] or max(r["actorHp"])==0:
            end="defeat"
        elif term["status"]=="failed" and term["remaining"]<=0:
            end="game-timeout"
        elif r["outcome"]=="timeout":
            end="observation-cutoff"
        else:
            end=r["outcome"]
        first_hits=sorted(round(e["t"]*60) for e in r["hurtEvents"] if e["actor"]==1 and e["sourceSkill"]=="FK01")
        rows.append(dict(run=label,seed=r["seed"],observedCue=first.get("cue"),inputTick=first.get("delivered"),activeTick=first.get("firstActive"),
                         openingHit147=147 in first_hits, firstHeroFK01Hit=first_hits[0] if first_hits else None,
                         seconds=r["elapsedTicks"]/60,end=end,heroHp=r["actorHp"][0],allyHp=r["actorHp"][1],bossHp=r["bossHp"],sha256=hashlib.sha256(raw).hexdigest()))
assert len(rows)==20
with (args.out/"results.csv").open("w",encoding="utf-8-sig",newline="") as stream:
    writer=csv.DictWriter(stream,fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
