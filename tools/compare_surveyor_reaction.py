"""Compare matched real-browser battles across displayed-frame reaction and key-delivery delays."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import median

def read_group(path):
    with gzip.open(path, "rt", encoding="utf8") as stream:
        return [json.loads(line) for line in stream]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    groups = [("legacy6", None, None), ("r0-d0",0,0)]
    groups += [(f"r{reaction}-d{delay}", reaction, delay) for reaction in (15,24) for delay in (0,15,30)]
    controls = read_group(args.directory/"legacy6.jsonl.gz")
    assert controls and len(set(r["seed"] for r in controls)) == len(controls)
    rows = []
    for name, reaction, delay in groups:
        trials = read_group(args.directory/f"{name}.jsonl.gz")
        outcomes, sources = Counter(), Counter()
        seconds, remaining_hp, hurts, last_hits = [], [], [], []
        for old,new in zip(controls,trials,strict=True):
            assert (old["seed"],old["setup"]) == (new["seed"],new["setup"])
            assert old["setup"]["bossHp"] == 137000 and new["skill"] == "regular"
            r = new["result"]
            if reaction is not None:
                assert (r["reaction"], r["lag"]) == (reaction, delay)
                assert r["deliveries"] > 0 and r["deliveredActions"] > 0
                samples = r["visualSamples"]
                assert samples and all(d-s == reaction and key-d == delay for s,d,key,*_ in samples)
            outcome = r["outcome"]
            if outcome=="timeout" and r["terminalState"]["phase"]=="combat":
                outcome = "observation-cutoff"
            outcomes[outcome] += 1
            if outcome == "loss":
                cause = r["deathCause"]
                final_hit = cause.get("lastObservedHurt",cause)
                last_hits.append(final_hit.get("sourceSkill","unattributed"))
            sources.update(hit.get("sourceSkill","unattributed") for hit in r["hurtEvents"])
            seconds.append(round(r["elapsedTicks"]/60,2))
            remaining_hp.append(r["bossHp"])
            hurts.append(len(r["hurtEvents"]))
        rows.append({"group":name,"reactionTicks":reaction,"deliveryTicks":delay,
                     "outcomes":dict(outcomes),"seconds":seconds,"medianSeconds":round(median(seconds),3),
                     "remainingBossHp":remaining_hp,"receivedHits":hurts,
                     "receivedByMove":dict(sources),"lastHits":dict(Counter(last_hits))})
    pulse_dir=args.directory/"visible-pulse"
    pulse=[]
    if pulse_dir.exists():
        for base in rows[2:]:
            name=base["group"]
            old=read_group(args.directory/f"{name}.jsonl.gz")
            new=read_group(pulse_dir/f"{name}.jsonl.gz")
            samples=[]
            for a,b in zip(old,new,strict=True):
                assert a["seed"]==b["seed"] and a["setup"]==b["setup"]
                first,second=a["result"],b["result"]
                assert (first["reaction"],first["lag"])==(second["reaction"],second["lag"])
                assert second["pulseLog"]
                for event in second["pulseLog"]:
                    if event["press"] is not None:
                        assert event["press"]>=event["seen"]+second["reaction"]
                        assert event["arrival"]-event["press"]==second["lag"]
                def count_hit(run,actor_only=False):
                    return sum(h.get("sourceSkill")=="TS03" and (not actor_only or h["actor"]==1)
                               for h in run["hurtEvents"])
                samples.append({"seed":b["seed"],"before":first["outcome"],"after":second["outcome"],
                    "secondsBefore":round(first["elapsedTicks"]/60,2),"secondsAfter":round(second["elapsedTicks"]/60,2),
                    "pulseHitsBefore":count_hit(first),"pulseHitsAfter":count_hit(second),
                    "travelerPulseHitsBefore":count_hit(first,True),"travelerPulseHitsAfter":count_hit(second,True),
                    "endBossHp":second["bossHp"],"lastHit":second["hurtEvents"][-1].get("sourceSkill") if second["hurtEvents"] else None})
            pulse.append({"group":name,"paired":samples,
                         "medianAfter":round(median(x["secondsAfter"] for x in samples),3),
                         "wins":sum(x["after"]=="win" for x in samples)})
    target=args.directory/"comparison.json"
    target.write_text(json.dumps({"hp":137000,"seeds":[r["seed"] for r in controls],"groups":rows,"timedJump":pulse},
                                 indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print([(r["group"],r["outcomes"],r["medianSeconds"],r["lastHits"]) for r in rows])

if __name__=="__main__":
    main()
