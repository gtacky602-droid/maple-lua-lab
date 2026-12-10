"""Compare the same seeds, equipment and displayed-body inputs with two Surveyor HP totals."""
import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean


def read(source):
    with gzip.open(source, "rt", encoding="utf8") as stream:
        return [json.loads(line) for line in stream]


def summarize(rows):
    results = [row["result"] for row in rows]
    wins = [r["elapsedTicks"]/60 for r in results if r["outcome"] == "win"]
    hits = Counter(hit.get("sourceSkill",hit["observedMove"]) for r in results for hit in r["hurtEvents"])
    return {
        "startingBossHp": results[0]["opening"]["bossHp"],
        "wins":len(wins), "runs":len(rows),
        "meanWinSeconds":round(mean(wins),3) if wins else None,
        "rangeWinSeconds":[min(wins),max(wins)] if wins else None,
        "unhurtWins":sum(r["outcome"]=="win" and not r["hurtEvents"] for r in results),
        "receivedHits":dict(hits),
        "observationCutoffs":sum(r["outcome"]=="timeout" and r["terminalState"]["phase"]=="combat" for r in results),
    }


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    a=p.parse_args()
    result={}
    for skill in ("regular","expert"):
        sources={key:a.directory/f"{key}-surveyor-p2-{skill}.jsonl.gz" for key in ("locked","counter","holdout","hp137")}
        groups={key:read(path) for key,path in sources.items()}
        assert {k:len(v) for k,v in groups.items()} == {"locked":3,"counter":3,"holdout":12,"hp137":12}
        for r,hp in zip(groups["holdout"],groups["hp137"],strict=True):
            assert (r["seed"],r["skill"],r["result"]["decisionTicks"])==(hp["seed"],hp["skill"],hp["result"]["decisionTicks"])
            assert r["sources"]=={k:v for k,v in hp["sources"].items() if k!="diagnostic/surveyor-hp"}
            assert r["setup"]["bossHp"]==233200 and hp["setup"]["bossHp"]==137000
            assert {k:v for k,v in r["setup"].items() if k!="bossHp"}=={k:v for k,v in hp["setup"].items() if k!="bossHp"}
        result[skill]={"groups":{key:summarize(rows) for key,rows in groups.items()},
            "files":{path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in sources.values()},
            "paired":[{"seed":r["seed"],"parentTicks":r["result"]["elapsedTicks"],"candidateTicks":h["result"]["elapsedTicks"],
                "parentOutcome":r["result"]["outcome"],"candidateOutcome":h["result"]["outcome"]} for r,h in zip(groups["holdout"],groups["hp137"])]}
    (a.directory/"comparison.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n","utf8")
    print([(k,v["groups"]["holdout"],v["groups"]["hp137"]) for k,v in result.items()])


if __name__=="__main__":
    main()
