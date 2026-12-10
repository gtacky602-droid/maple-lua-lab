"""Resolve full Web attempts and list gaps without merging distinct gameplay policies."""
import argparse
import csv
import gzip
import hashlib
import json
import statistics
import zipfile
from collections import Counter
from itertools import product
from pathlib import Path

p=argparse.ArgumentParser()
for k in ("game","sol","formal","loom","fresh","out"):
    p.add_argument(k,type=Path)
p.add_argument("--allow-partial",action="store_true")
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
def read(path): return json.loads(path.read_bytes())
def extract(path): return json.loads(gzip.decompress(path.read_bytes()))
def records(path): return [json.loads(l) for l in gzip.decompress(path.read_bytes()).splitlines() if l.strip()]
def csv_write(path,rows):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader()
        for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()})
def outcome(r):
    t=r["terminalState"];end=r["outcome"]
    if end=="timeout":
        assert t.get("status")!="failed" and t.get("phase")!="respawn" and r["bossHp"]>0
        return "observation-censored",""
    if end=="win":
        assert t["phase"]=="respawn"
        return "win",""
    if end!="loss":return "unresolved",""
    reason=r["deathCause"] or {}
    if reason.get("reason")=="apep-heart-defense-failed":return "loss","apep-heart-defense-failed"
    assert max(r["actorHp"])==0 or t.get("status")=="failed" or t["returns"]>t["initialReturns"],(r["bossId"],t,r["actorHp"],r["deathCause"])
    if max(r["actorHp"])==0 and reason.get("sourceSkill"):
        return "loss",reason["sourceSkill"]
    h=(r["hurtEvents"] or [{}])[-1]
    if h.get("sourceSkill") and any(e["kind"]=="return" and 0<=e["t"]-h["t"]<=2/60+1e-6 for e in r.get("terminalEvents",[])):
        return "loss",h["sourceSkill"]
    return "loss",""

proposals=read(a.sol/"proposed-values.json")["weekly_bosses"]
specs={r["id"]:r for r in read(a.game/"content/weekly-boss-spawns.json")["weeklyBosses"]}
details=[];cells=[];bosses=[];card_rows=[]
labels={
 "dvalin":"crystal location and jump; no explicit claw/guard or on-step controller",
 "andrius":"generic aim and jump; no dedicated high-platform or P2 ice-pattern input",
 "surveyor":"base fallback position; no dedicated stripe or cleanse-pad input",
 "loom":"targets live shuttles, then the exposed core",
 "childe":"generic dodge and attack; no dedicated mark-clearing or sequence navigation",
 "azhdaha":"generic movement and attack; no explicit elemental-phase route",
 "signora":"collects and spends visible moths on the cocoon; no dedicated temperature rotation",
 "raiden":"generic movement and attack; no complete multi-arm or shield sequence",
 "shouki":"interact/confirm for visible aim flags; no complete energy-block/floor routing",
 "apep":"prioritizes unguarded defense units and visible shelter domes",
}
for proposal in proposals:
    identity=proposal["id"];spec=specs[identity];controller=spec["controller"]
    cohorts={}
    def collect(raw,name,source,sha):
        r=raw["result"];key=(r["skill"],r["gear"],"solo" if r["party"]=="solo" else "companion")
        assert r["bossId"]==identity and r["opening"]["level"]==proposal["level_used"] and r["opening"]["bossHp"]==proposal["P2"]["hp"]
        assert (r["opening"]["allyHp"]==0)==(key[2]=="solo")
        assert all(old["sourcePolicy"]==name for old in cohorts.get(key,[]))
        tag,fatal=outcome(r)
        hits=Counter();taken=Counter()
        for e in r["damageEvents"]:hits[str(e["target"])]+=e["amount"]
        for e in r["hurtEvents"]:taken[e.get("sourceSkill") or "unknown"]+=e["amount"]
        obs=dict(boss=identity,controller=controller,name=spec["name"],level=spec["level"],skill=key[0],
            gear=key[1],party=key[2],companion=r["party"] if key[2]=="companion" else "",seed=r["seed"],sourcePolicy=name,source=source,
            sha256=sha,primary=spec["entity"],bossHpStart=r["opening"]["bossHp"],bossHpEnd=r["bossHp"],
            playerStats=raw["setup"]["actors"],endActorHp=r["actorHp"],outcome=tag,seconds=round(r["simulatedSeconds"],5),requestedTicks=r["elapsedTicks"],unobservedTicks=round(r["simulatedSeconds"]*60-r["elapsedTicks"]),
            deathCause=fatal,terminal=r["terminalState"],phaseAndMoveChanges=r["phases"],incoming=taken,damageByTarget=hits,
            sourcedInteractions=r["mechanicInputs"],policyCoverage=labels[controller])
        seen={}
        for at,card,phase in r["phases"]:
            if card not in ["unidentified","transition-unattributed"]:
                seen.setdefault(card,[]).append((at,phase))
        for card in sorted(set(seen)|set(taken)):
            phases=seen.get(card,[])
            card_rows.append(dict(boss=identity,skill=key[0],gear=key[1],party=key[2],seed=r["seed"],sourcePolicy=name,
                move=card,firstSeenTick=phases[0][0] if phases else None,lastPhaseChangeTick=phases[-1][0] if phases else None,
                lastObservedPhase=phases[-1][1] if phases else "",observedIncoming=taken.get(card,0),
                encounterEnd=tag,confirmedDeath=(tag=="loss" and fatal==card)))
        details.append(obs);cohorts.setdefault(key,[]).append(obs)
    if controller=="loom":
        for path in sorted(a.loom.glob("*.gz")):
            collect(extract(path),"loom-targeted",str(path),hashlib.sha256(path.read_bytes()).hexdigest())
    else:
        if controller in ("andrius","surveyor"):
            for skill in ("regular","expert"):
                path=(a.formal/f"p2-andrius-{skill}.jsonl.gz" if controller=="andrius" else a.game/f"evidence/p2-web-five/surveyor-timings/surveyor-p2-{skill}.jsonl.gz")
                for raw in records(path):
                    collect(raw,"five-site-default",str(path),hashlib.sha256(path.read_bytes()).hexdigest())
        for path in sorted((a.fresh/identity).glob("*.json.gz")):
            collect(extract(path),"weekly-default",str(path),hashlib.sha256(path.read_bytes()).hexdigest())
    for skill,gear,party in product(["novice","regular","expert"],["behind","standard","ahead"],["solo","companion"]):
        group=cohorts.get((skill,gear,party),[])
        c=Counter(r["outcome"] for r in group);wins=[r["seconds"] for r in group if r["outcome"]=="win"]
        cells.append(dict(boss=identity,name=spec["name"],level=spec["level"],controller=controller,skill=skill,gear=gear,party=party,
            sourcePolicy=group[0]["sourcePolicy"] if group else "",attempts=len(group),wins=c["win"],losses=c["loss"],
            gameTimeout=0,observationCensored=c["observation-censored"],unresolved=c["unresolved"],
            meanWinSeconds=round(statistics.mean(wins),3) if wins else None,deathCauses=dict(Counter(r["deathCause"] for r in group if r["deathCause"])),
            unknownDeaths=sum(r["outcome"]=="loss" and not r["deathCause"] for r in group)))
    current=cells[-18:]
    bosses.append(dict(boss=identity,controller=controller,name=spec["name"],level=spec["level"],hp=proposal["P2"]["hp"],
        damageScale=proposal["P2"]["damage_scale"],perHitCap=proposal["P2"]["per_hit_cap"],
        measured=sum(r["attempts"]>0 for r in current),decided=sum(r["wins"]+r["losses"]+r["gameTimeout"]>0 for r in current),
        **{field:sum(r[field] for r in current) for field in ("attempts","wins","losses","gameTimeout","observationCensored","unresolved")},
        policyCoverage=labels[controller]))
    if len(cohorts)==18 and controller!="loom":
        with zipfile.ZipFile(a.out/(controller+"-new-trials.zip"),"w") as z:
            for path in sorted((a.fresh/identity).glob("*.json.gz")):
                z.writestr(zipfile.ZipInfo(path.name),path.read_bytes())
    if cohorts:
        (a.out/(controller+".json")).write_text(json.dumps({"boss":bosses[-1],"cells":current},ensure_ascii=False,indent=2)+"\n",encoding="utf8")
if not a.allow_partial: assert len(bosses)==10 and all(r["measured"]==18 for r in bosses)
csv_write(a.out/"cells.csv",cells);csv_write(a.out/"bosses.csv",bosses)
csv_write(a.out/"move-observations.csv",card_rows)
(a.out/"trials.jsonl.gz").write_bytes(gzip.compress(b"".join((json.dumps(d,ensure_ascii=False,separators=(",",":"))+"\n").encode() for d in details),mtime=0))
print([(r["controller"],r["measured"],r["wins"],r["losses"],r["observationCensored"]) for r in bosses])
