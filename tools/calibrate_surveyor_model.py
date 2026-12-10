"""Evaluate the Sol fight loop with observed first-stage contacts and per-actor mark state."""
import argparse
import gzip
import hashlib
import inspect
import json
import statistics
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

def read(path):
    return json.loads(path.read_bytes())

def rows(path):
    with gzip.open(path,"rt",encoding="utf8") as stream:
        return [json.loads(line)["result"] for line in stream]

def instrument(sol):
    code=inspect.getsource(sol.fight)
    def substitute(old,new):
        nonlocal code
        assert code.count(old)==1
        code=code.replace(old,new)
    substitute("    hp = enemy['hp']", """    hp = enemy['hp']
    output = [[0.,0.],[0.,0.]]
    visits = {}
    marks = [0.,0.]
    roleAt = None
    impacts = []""")
    substitute("            hp -= critical if (actor.crit and rnd() < actor.crit) else plain", """            damage = critical if (actor.crit and rnd() < actor.crit) else plain
            owner=actors.index(actor)
            damage *= enemy.get('actorScale',[[1,1],[1,1]])[active][owner]
            output[active][owner] += damage
            hp -= damage""")
    substitute("                            hp -= skill[7] * skill[3]", """                            value=skill[7]*skill[3]
                            output[active][1]+=value
                            hp-=value""")
    substitute("            if not (tier['lapse'] and rnd() < tier['lapse']):", """            if 'roleRisk' in enemy:
                contactKey = (active,move_id)
                seen = visits.get(contactKey,0)
                visits[contactKey]=seen+1
                rates=enemy['roleRisk']
                chance=rates[f'{active+1}/{move_id}/'+('first' if seen==0 else 'repeat')]
                avoided = chance==0 or (chance<1 and rnd()>=chance)
            elif not (tier['lapse'] and rnd() < tier['lapse']):""")
    substitute("            hits_taken += 1", """            if 'roleRisk' in enemy:
                if move_id=='TS02' and marks[active]>now:
                    if enemy.get('withFeedback'):
                        taken=min(hit_cap,math.floor((impact['damage']+enemy['feedback'])*scale))
                    marks[active]=0
                if move_id=='TS01':
                    marks[active]=now+enemy['markSeconds']
                impacts.append([round(now,3),active+1,move_id,taken])
            hits_taken += 1""")
    substitute("                    traveler_dead = True","                    traveler_dead = True\n                    roleAt=now")
    substitute("    return {'win': won","    return {'output':output,'remaining':max(0,hp),'switch':roleAt,'impacts':impacts,'win': won")
    ns=dict(vars(sol));exec(code,ns)
    return ns["fight"]

def fit(rows, spec):
    """Fit only attack opportunities that end before second 33, including misses."""
    counts=defaultdict(Counter)
    ds=defaultdict(float)
    exposure=Counter()
    for row in rows:
        hp=[426,390]
        hurts=row["hurtEvents"]
        start=spec["noticeTicks"]/60
        casts=Counter(); index=0; switched=None
        while start<33:
            ident=spec["rotations"][0][index%3]; move=spec["moves"][ident]
            at=start+move["warning"]/60
            if at>33: break
            role=1 if hp[0]>0 else 2
            bucket="first" if not casts[(role,ident)] else "repeat"
            c=counts[f"{role}/{ident}/{bucket}"]
            c["attempts"]+=1;casts[(role,ident)]+=1
            # Impact may occur later within an active zone, never assign a different card.
            inside=[h for h in hurts if h["sourceSkill"]==ident and start<=h["t"]<start+move["total"]/60]
            assert all(h["actor"]==role for h in inside) and len(inside)<=1
            if inside:
                h=inside[0]; c["hits"]+=1; hp[role-1]-=h["amount"]
                if role==1 and hp[0]<=0: switched=h["t"]
            start+=move["total"]/60;index+=1
        assert switched is not None
        for e in row["damageEvents"]:
            if e["target"]==99000001 and e["at"]<=33:
                ds[(int(e["at"]>=switched),e["actor"]-1)]+=e["amount"]
        exposure[0]+=switched;exposure[1]+=33-switched
    rates={}
    for role in (1,2):
        for ident in spec["rotations"][0]:
            for bucket in ("first","repeat"):
                k=f"{role}/{ident}/{bucket}"
                ref=counts[k] if counts[k]["attempts"] else counts[f"{role}/{ident}/first"]
                rates[k]=ref["hits"]/ref["attempts"]
    return counts,rates,[[ds[(r,owner)] for owner in (0,1)] for r in (0,1)],exposure

def main():
    p=argparse.ArgumentParser()
    for k in ("sol","game","formal","sensor","out"):
        p.add_argument(k,type=Path)
    args=p.parse_args()
    sys.path.insert(0,str(args.sol.resolve()))
    assert hashlib.sha256((args.sol/"simulate.py").read_text(encoding="utf8").encode()).hexdigest()=="e8fbc2291b34e26c86378f364cdc8a200c2c4c48c0c8c7ef73470352a80b814f"
    import simulate as sol, sync_fixtures as sync
    source=read(args.sol/"results.json")
    ident="original-tide-surveyor"
    override=source["boss_overrides"]["P2"]["weekly|"+ident]
    party=sol.party_for(30,"standard","duo",source["p2_rules"])
    assert [(x["atk"],x["maxhp"]) for x in party]==[(153,426),(93,390)]
    def find(xs): return next(x for x in xs if x["id"]==ident)
    old=sol.boss_enemy(find(sol.FX["weekly_bosses"]),override)
    sync.ROOT=str(args.game)
    current=sol.boss_enemy(find(sync.weekly_bosses()),override)
    spec=find(read(args.game/"content/weekly-boss-spawns.json")["weeklyBosses"])
    prefix=deepcopy(current)
    prefix.update(rotation=spec["rotations"][0],rest=0,notice=spec["noticeTicks"]/60,feedback=spec["feedbackDamage"],markSeconds=spec["markSeconds"])
    for m in prefix["moves"]:
        if m["id"] in prefix["rotation"]:
            v=spec["moves"][m["id"]]
            m["total"]=v["total"]/60
            m["impacts"][0]["at"]=v["warning"]/60
    fight=instrument(sol)
    evidence={"originalRotation":old["rotation"],"stageOneRotation":prefix["rotation"],"official1000":read(args.formal/"summary.json")["comparison"],"policies":{}}
    for skill,tier in [("regular","average"),("expert","skilled")]:
        allrows=rows(args.formal/f"surveyor-p2-{skill}.jsonl.gz")
        train,test=allrows[:20],allrows[20:]
        assert len(test)==10 and len(set(r["seed"] for r in allrows))==30
        seeds=[r["seed"] for r in test]
        t=sol.A["skill_tiers"][tier]
        def run(enemy,seeds):
            return [fight(s,party,enemy,t) for s in seeds]
        counts,rates,dmg,exposure=fit(train,spec)
        model={"original":run(old,seeds),"currentTiming":run(current,seeds),"stageOne":run(prefix,seeds)}
        risk=deepcopy(prefix);risk.update(roleRisk=rates,uptime=1)
        baseline=sol.fight(seeds[0],party,old,t)
        assert all(model["original"][0][k]==v for k,v in baseline.items())
        saved=sol.A["companion_splash"]["beidou"];sol.A["companion_splash"]["beidou"]=0
        try:
            model["observedContactNoFeedback"]=run(risk,seeds)
            risk["withFeedback"]=True
            model["withFeedback"]=run(risk,seeds)
            # Fix actor output scales using only the first 33 seconds of the training runs.
            fitting=deepcopy(risk); fitting["limit"]=33
            estimate=run(fitting,[r["seed"] for r in train])
            scales=[[1.,1.],[1.,1.]]
            for role in (0,1):
                for owner in (0,1):
                    expected=sum(r["output"][role][owner] for r in estimate)
                    scales[role][owner]=dmg[role][owner]/expected if expected else 1.
            risk["actorScale"]=scales
            model["calibrated"]=run(risk,seeds)
        finally:
            sol.A["companion_splash"]["beidou"]=saved
        sensor=rows(args.sensor/f"{skill}-marks.jsonl.gz")
        for obs,base in zip(sensor,train):
            assert obs["seed"]==base["seed"] and obs["hpMoveTraceSha256"]==base["hpMoveTraceSha256"]
            assert obs["hurtEvents"]==base["hurtEvents"] and obs["outgoing"]==base["outgoing"]
        def describe(rs):
            return {"wins":sum(r["win"] for r in rs),"n":len(rs),"endSeconds":statistics.mean(r["time"] for r in rs),
                    "remainingHp":statistics.mean(r["remaining"] for r in rs),"damageDealt":statistics.mean(233200-r["remaining"] for r in rs),
                    "received":statistics.mean(r["damage"] for r in rs),"hits":statistics.mean(r["hits"] for r in rs),"causes":dict(Counter(r["cause"] for r in rs))}
        evidence["policies"][skill]={
            "sha256":{n:hashlib.sha256(loc.read_bytes()).hexdigest() for n,loc in
                      [("formal",args.formal/f"surveyor-p2-{skill}.jsonl.gz"),("sensor",args.sensor/f"{skill}-marks.jsonl.gz")]},
            "trainSeeds":[r["seed"] for r in train],"testSeeds":seeds,"contactFit":counts,"rates":rates,"fitSeconds":33,"scales":scales,
            "dealtDpsByActiveRole":[[v/exposure[i] for v in vs] for i,vs in enumerate(dmg)],
            "stages":{k:describe(rs) for k,rs in model.items()},
            "markSignals":[r["mechanicInputs"] for r in sensor],
            "evaluation":[{"seed":r["seed"],"observed":{"t":r["simulatedSeconds"],"hp":r["bossHp"],"cause":r["deathCause"],"hurts":r["hurtEvents"]},"prediction":pred} for r,pred in zip(test,model["calibrated"])],
        }
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":
    main()
