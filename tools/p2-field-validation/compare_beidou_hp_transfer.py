"""Verify a predeclared HP-only pairing using actual Web HP, damage and timeout events."""
import gzip
import json
from pathlib import Path
from statistics import median

def records(path):
    with gzip.open(path,"rt",encoding="utf8") as stream:
        return list(map(json.loads,stream))

def classify(row):
    result=row["result"]
    if result["outcome"]=="win":
        assert result["bossHp"]==0
        return "win"
    end=result["terminalState"]
    assert result["outcome"]=="loss" and end["remaining"]==0 and end["status"]=="failed"
    assert end["returns"]==end["initialReturns"]
    return "timeLimit"

def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    root=args.directory
    original=records(root.parent/"p2-beidou-matrix/web-traces.jsonl.gz")
    plan=json.loads((root/"plan.json").read_bytes())
    hp=plan["candidateHp"]
    report={}
    for party in ("solo","duo"):
        historic=[q["trial"] for q in original if q["cell"]==f"expert-ahead-{party}-new"]
        for start in (30,260):
            runs=records(root/f"{party}-{start}.jsonl.gz")
            assert len(runs)==len(set(r["seed"] for r in runs))==10
            assert all(r["setup"]["bossHp"]==hp for r in runs)
            stats=[]
            for old,new in zip(historic,runs,strict=True):
                setup={k:v for k,v in new["setup"].items() if k!="bossHp"}
                assert setup=={k:v for k,v in old["setup"].items() if k!="bossHp"}
                r=new["result"]
                entry={"seed":new["seed"],"outcome":classify(new),"seconds":round(r["elapsedTicks"]/60,2),
                       "endBossHp":r["bossHp"],"endActorHp":r["actorHp"]}
                if start==30:
                    originalResult=old["result"]
                    assert old["seed"]==new["seed"]
                    predicted=plan["parentHp"]-originalResult["bossHp"]>=hp
                    assert predicted==(entry["outcome"]=="win")
                    if not predicted:
                        assert plan["parentHp"]-originalResult["bossHp"]==hp-r["bossHp"]
                    entry["priorDamageAtOriginalHp"]=plan["parentHp"]-originalResult["bossHp"]
                stats.append(entry)
            wins=[r["seconds"] for r in stats if r["outcome"]=="win"]
            report[f"{party}-{start}"]={"wins":len(wins),"gameTimeouts":len(stats)-len(wins),
                                        "medianVictorySeconds":round(median(wins),2) if wins else None,"trials":stats}
    for group,predicted in plan["pairedPrediction"].items():
        if group!="n":assert report[f"{group}-30"]["wins"]==predicted
    for start in (30,260):
        assert [r["seed"] for r in report[f"duo-{start}"]["trials"]]==[r["seed"] for r in report[f"solo-{start}"]["trials"]]
    assert not ({r["seed"] for r in historic} & {r["seed"] for r in report["duo-260"]["trials"]})
    (root/"comparison.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print({k:(v["wins"],v["gameTimeouts"],v["medianVictorySeconds"]) for k,v in report.items()})
if __name__=="__main__":main()
