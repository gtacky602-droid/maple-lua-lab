"""Reconcile recorded Web battles without counting artificial cutoffs as defeats."""
import argparse
import csv
import gzip
import hashlib
import itertools
import json
import statistics
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

def get(path): return json.loads(path.read_bytes())
def load_gz(path): return json.loads(gzip.decompress(path.read_bytes()))
def nd(raw): return [json.loads(line) for line in raw.splitlines() if line.strip()]
def git(ref,path): return subprocess.check_output(["git","show",ref+":"+path])
def grid_record(table): return [dict(zip(table["columns"],r)) for r in table["rows"]]
p=argparse.ArgumentParser()
for name in ("game","sol","outputs","loom","out"): p.add_argument(name,type=Path)
a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
ids={r["id"]:("weekly",r["name"]) for r in get(Path("content/encounters.json"))["encounters"] if r["kind"]=="weekly"}
ids.update({r["id"]:("stygian",r["name"]) for r in get(Path("content/stygian-encounters.json"))["encounters"]})
assert Counter(k for k,n in ids.values())=={"weekly":16,"stygian":7}
levels={row["bossId"]:row["usesLevel"] for row in get(Path("evidence/web-boss-calibration-summary/admission-levels.json"))}
values=get(a.sol/"proposed-values.json")
available={(x["id"],"weekly"):x["level_used"] for x in values["weekly_bosses"]}
available.update({tuple(x["id"].split(":")):x["level_used"] for x in values["stygian_bosses"]})
assert len(available)==15
data=defaultdict(list); sources={}
def cite(key,file,raw):
    sources[key]={"source":str(file),"sha256":hashlib.sha256(raw).hexdigest()}
def mode(b): return "weekly" if ids[b][0]=="weekly" else "extreme"
def add(cohort,variant,b,m,skill,gear,party,seed,end,seconds,source,cause=None,term=None):
    assert b in ids
    out={"win":"win","loss":"loss","timeout":"observation-censored","departed":"unresolved","solo-ally-revived":"unresolved"}[end]
    if m!="weekly" and term and term.get("status")=="failed" and term.get("remaining") is not None and term["remaining"]<=0 and term.get("returns",0)==term.get("initialReturns",0):
        out="game-timeout";cause=None
    if out!="loss":cause=None
    gear={"early":"behind","current":"standard","advanced":"ahead"}.get(gear,gear)
    key=(cohort,variant,b,m,skill,gear,"solo" if party=="solo" else "companion")
    data[key].append((seed,out,seconds,cause,source,party))
def emitted_cause(row):
    events=row.get("terminalEvents",[])
    if any(e["kind"]=="apep-heart-defense-failed" for e in events):return "apep-heart-defense-failed"
    death=row.get("deathCause") or {}
    if death.get("sourceSkill") and row.get("actorHp")==[0,0]:
        return death["sourceSkill"]
    if death.get("reason")=="apep-heart-defense-failed":return death["reason"]
    # Accept only a source-tagged fatal hit followed by return within 2 ticks.
    if row.get("hurtEvents"):
        h=row["hurtEvents"][-1]
        if h.get("sourceSkill") and any(e["kind"]=="return" and 0<=e["t"]-h["t"]<=2/60+1e-6 for e in events):
            return h["sourceSkill"]
    return None
for group in ("weekly-matrix","stygian-matrix","stygian-expert"):
    path=f"evidence/web-boss-combat/{group}/attempts.ndjson";raw=git("c5b91b92",path);src="archive-"+group;cite(src,"c5b91b92:"+path,raw)
    for r in nd(raw):
        add("early-unarmed-"+("repeat" if group=="stygian-expert" else "matrix"),"standard",r["bossId"],mode(r["bossId"]),r["skill"],r["gear"],r["party"],r["seed"],r["outcome"],r["elapsedTicks"]/60,src,emitted_cause(r),r.get("terminalState"))
old=Path("evidence/web-boss-calibration-summary");fatal={(r["boss"],r["skill"],r["gear"],r["party"],r["seed"]):r["finalHitSkill"] for r in get(old/"loss-replays.json")["rows"] if r["matched"]}
cite("legacy",old/"trial-index.json",(old/"trial-index.json").read_bytes())
for b,s,g,p,tries in get(old/"trial-index.json")["rows"]:
    for seed,end,t,*_ in tries: add("legacy-equipped","standard",b,mode(b),s,g,p,seed,end,t/60,"legacy",fatal.get((b,s,g,p,seed)))
for file,cohort in [("trials.json","r473-matrix"),("mixed-trials.json","r473-mixed")]:
    path="evidence/web-boss-calibration-r473/"+file;raw=git("073120ce",path);cite(cohort,"073120ce:"+path,raw)
    for r in grid_record(json.loads(raw)):
        b=r["bossId"];add(cohort,"standard",b,mode(b),r["skill"],r["gear"],r["party"],r["seed"],r["outcome"],r["elapsedTicks"]/60,cohort)
path="evidence/web-boss-paired-r496/trials.json.gz";raw=git("073120ce",path);cite("r496","073120ce:"+path,raw)
paired=grid_record(json.loads(gzip.decompress(raw)))
for r in paired:
    b=r["bossId"];s,g,p=r["skill"],r["gear"],r["party"]
    grams={"early":"behind","current":"standard","advanced":"ahead"}
    k=("r473-mixed","standard",b,mode(b),s,grams[g],"solo" if p=="solo" else "companion")
    assert any(row[:3]==(r["seed"],r["oldOutcome"],r["oldTicks"]/60) for row in data[k])
    why="WD05" if b=="boss-29010101" and r["newOutcome"]=="loss" else None
    add("r496-paired","standard",b,mode(b),s,g,p,r["seed"],r["newOutcome"],r["newTicks"]/60,"r496",why)
    if why:
        data[k]=[(seed,o,t,why if seed==r["seed"] else cause,src,who) for seed,o,t,cause,src,who in data[k]]
def ingest_full(file,cohort):
    raw=file.read_bytes();src=str(file);cite(src,file,raw)
    for rec in nd(gzip.decompress(raw)):
        r=rec["result"];b=r["bossId"]
        add(cohort,rec["variant"],b,"weekly" if ids[b][0]=="weekly" else rec["setup"]["mode"],r["skill"],r["gear"],r["party"],r["seed"],r["outcome"],r["elapsedTicks"]/60,src,emitted_cause(r),r.get("terminalState"))
formal=a.outputs/"maple-p2-boss-web-37dd35fd"
for file in sorted(formal.glob("*.jsonl.gz")): ingest_full(file,"five-site-default")
for file in sorted((a.game/"evidence/p2-web-five/surveyor-timings").glob("*.jsonl.gz")): ingest_full(file,"five-site-default")
for probe in sorted((formal/"probes").glob("*.gz")):
    if probe.name in ["bait-jump.gz","wait-walk.gz","wolf-floor-expert.gz","hp317300.gz"]:
        ingest_full(probe,"diagnostic-"+probe.stem)
for probe in sorted((a.outputs/"maple-p2-web-validation").glob("*-surveyor-p2-*.jsonl.gz")):
    ingest_full(probe,"surveyor-"+probe.name.split("-")[0])
loom_trials=[]
loom_spec=next(v for v in get(Path("content/weekly-boss-spawns.json"))["weeklyBosses"] if v["id"]=="original-twin-shuttle-loom")
categories={loom_spec["entity"]:"core",loom_spec["shuttles"][0]["entity"]:"leftShuttle",loom_spec["shuttles"][1]["entity"]:"rightShuttle"}
for file in sorted(a.loom.glob("*.json.gz")):
    raw=file.read_bytes();cite(file.name,file,raw);d=json.loads(gzip.decompress(raw));r=d["result"]
    dmg=Counter()
    for e in r["damageEvents"]:dmg[categories[e["target"]]]+=e["amount"]
    end=r["outcome"]
    if end=="timeout": assert r["terminalState"]["phase"]=="combat" and r["bossHp"]>0 and max(r["actorHp"])>0
    elif end=="win": assert r["terminalState"]["phase"]=="respawn" and r["bossHp"]==0
    else: assert max(r["actorHp"])==0 or r["terminalState"]["returns"]>r["terminalState"]["initialReturns"]
    loom_trials.append(dict(skill=r["skill"],gear=r["gear"],party=r["party"],seed=r["seed"],outcome="observation-censored" if end=="timeout" else end,seconds=r["elapsedTicks"]/60,bossHp=r["bossHp"],deathCause=emitted_cause(r),dealtTo=dict(dmg),sha256=sources[file.name]["sha256"]))
    add("loom-targeted","p2",r["bossId"],"weekly",r["skill"],r["gear"],r["party"],r["seed"],r["outcome"],r["elapsedTicks"]/60,file.name,emitted_cause(r),r["terminalState"])
(a.out/"loom-results.json").write_text(json.dumps(loom_trials,indent=2)+"\n",encoding="utf8")
assert sum(len(tries) for k,tries in data.items() if k[0]=="loom-targeted")==18
expansion=a.outputs/"maple-web-boss-coverage-audit/weekly-expansion"
for file in sorted(expansion.glob("*/*.json.gz")):
    if file.parent.name not in ids:
        continue
    raw=file.read_bytes();src=file.parent.name+"/"+file.name
    cite(src,file,raw)
    r=json.loads(gzip.decompress(raw))["result"]
    assert r["bossId"]==file.parent.name and ids[r["bossId"]][0]=="weekly"
    add("weekly-default","p2",r["bossId"],"weekly",r["skill"],r["gear"],r["party"],r["seed"],r["outcome"],r["simulatedSeconds"],src,emitted_cause(r),r["terminalState"])
stygian=a.outputs/"maple-web-boss-coverage-audit/stygian-expansion"
for file in sorted(stygian.glob("*/*.json.gz")):
    raw=file.read_bytes()
    record=json.loads(gzip.decompress(raw))
    r,setup=record["result"],record["setup"]
    boss,m=r["bossId"],setup["mode"]
    assert (boss,m) in available and m in ("normal","hard")
    assert file.parent.name==f"{boss}-{m}" and setup["level"]==available[boss,m]
    proposal=next(row for row in values["stygian_bosses"] if row["id"]==f"{boss}:{m}")
    assert setup["bossHp"]==r["opening"]["bossHp"]==proposal["P2"]["hp"]
    src="stygian/"+file.parent.name+"/"+file.name
    cite(src,file,raw)
    add("stygian-default","p2",boss,m,r["skill"],r["gear"],r["party"],r["seed"],r["outcome"],r["simulatedSeconds"],src,emitted_cause(r),r["terminalState"])
# Supplementary custom controllers have no calibrated novice/regular/expert category.
def custom(r,label,src):
    add(label,"p2","boss-29020101","weekly","specialist","standard","beidou",r["seed"],r["end"],r["ticks"]/60,src)
path=Path("evidence/p2-andrius-inputs/holdout/trials.jsonl.gz")
cite("wolf-holdout",path,path.read_bytes())
for r in nd(gzip.decompress(path.read_bytes())):custom(r,"wolf-platform-lag"+str(r["lagTicks"]),"wolf-holdout")
path=Path("evidence/p2-andrius-through-502/observations.jsonl.gz")
cite("wolf-through",path,path.read_bytes())
for r in nd(gzip.decompress(path.read_bytes())):
    if "end" in r:custom(r,"wolf-through-"+r["case"],"wolf-through")
def status(rs):
    c=Counter(r[1] for r in rs);wins=[r[2] for r in rs if r[1]=="win"]
    return dict(attempts=len(rs),wins=c["win"],losses=c["loss"],gameTimeouts=c["game-timeout"],observationCensored=c["observation-censored"],unresolved=c["unresolved"],
                meanWinSeconds=round(statistics.mean(wins),3) if wins else None,knownCauses=dict(Counter(r[3] for r in rs if r[3])),unknownDeaths=sum(r[1]=="loss" and not r[3] for r in rs))
cohorts=defaultdict(Counter); long=[]
for (co,v,b,m,s,g,p),ts in sorted(data.items()):
    row=status(ts);long.append(dict(cohort=co,variant=v,boss=b,mode=m,skill=s,gear=g,party=p,partner=sorted(set(r[5] for r in ts)),sources=sorted(set(r[4] for r in ts)),**row))
    cc=cohorts[co+"/"+v];cc["cells"]+=1
    for field in ["attempts","wins","losses","gameTimeouts","observationCensored","unresolved"]:cc[field]+=row[field]
def emit_csv(name,rows):
    with (a.out/name).open("w",encoding="utf-8-sig",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=rows[0].keys());w.writeheader()
        for row in rows:w.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in row.items()})
emit_csv("cohort-cells.csv",long)
result=[]
for v in ["standard","p2"]:
    targets=[(b,mode(b)) for b in ids]
    targets+=list(k for k in available if k not in targets)
    for (b,m),s,g,p in itertools.product(targets,["novice","regular","expert"],["behind","standard","ahead"],["solo","companion"]):
        eligible=[r for r in long if (r["variant"],r["boss"],r["mode"],r["skill"],r["gear"],r["party"])==(v,b,m,s,g,p)]
        # A single documented reference source per cell. Other measured controllers stay separate above.
        preferred=["r496-paired","r473-mixed","r473-matrix","five-site-default"] if v=="standard" else ["loom-targeted","five-site-default","weekly-default","stygian-default"]
        selected=next((r for co in preferred for r in eligible if r["cohort"]==co),None)
        key=(b,m);covered=key in available
        result.append(dict(variant=v,boss=b,name=ids[b][1],kind=ids[b][0],mode=m,level=available.get(key,levels[b]),p2ValuesAvailable=covered,skill=s,gear=g,party=p,
                           reference=selected["cohort"] if selected else "",otherCohorts=[r["cohort"] for r in eligible if r!=selected],
                           **{k:selected[k] if selected else v0 for k,v0 in status([]).items()}))
emit_csv("reference-matrix.csv",result)
boss_rows=[]
for v,b,m in sorted({(r["variant"],r["boss"],r["mode"]) for r in result}):
    cells=[r for r in result if (r["variant"],r["boss"],r["mode"])==(v,b,m)]
    assert len(cells)==18
    boss_rows.append(dict(variant=v,boss=b,name=ids[b][1],kind=ids[b][0],mode=m,level=cells[0]["level"],
                          p2ValuesAvailable=(b,m) in available,
                          measuredCells=sum(bool(r["attempts"]) for r in cells),
                          decidedCells=sum(bool(r["wins"]+r["losses"]+r["gameTimeouts"]) for r in cells),
                          missingCells=sum(not r["attempts"] for r in cells)))
emit_csv("boss-coverage.csv",boss_rows)
(a.out/"cohorts.json").write_text(json.dumps(dict(summary=cohorts,records=sources,pairedOverlapsVerified=len(paired)),ensure_ascii=False,indent=2)+"\n",encoding="utf8")
print({v:sum(r["attempts"]>0 for r in result if r["variant"]==v) for v in ["standard","p2"]})
print(json.dumps(cohorts,indent=1))
