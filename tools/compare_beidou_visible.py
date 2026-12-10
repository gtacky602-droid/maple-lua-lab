"""Identify outcomes, elapsed time and observed decisions for the same Beidou combat seeds."""
import argparse
from collections import Counter
import hashlib
import itertools
import gzip
import json
from pathlib import Path
from statistics import median


def metric(data):
    r=data['result']
    terminal=r['terminalState']
    last=next(reversed(r['hurtEvents']),{})
    if r['outcome']=='win':
        cause='clear'
    elif terminal.get('remaining')==0:
        cause='180-second limit'
    elif last and (not any(r['actorHp']) or terminal.get('returns',0)>terminal.get('initialReturns',0)):
        cause=f"actor {last['actor']}: {last['sourceSkill']}"
    else:
        raise ValueError((data['seed'],terminal,last))
    obs=r['observations']
    assert all(v['decision']-v['screen']==r['reaction'] and v['arrival']-v['decision']==r['lag'] for v in obs)
    assert any(v.get('guard') for v in obs) and any(v.get('zone') for v in obs)
    return {'seed':data['seed'],'ticks':r['elapsedTicks'],'seconds':round(r['elapsedTicks']/60,3),
            'end':r['outcome'],'cause':cause,'remainingBossHp':r['bossHp'],'lastDisplayedHp':r['actorHp'],
            'terminal':terminal,'lastHurt':last,'observations':len(obs),'dodgePresses':sum(v.get('action')=='dodge' for v in obs),
            'jumpPresses':sum(v.get('action')=='jump' for v in obs),'reaction':r['reaction'],'lag':r['lag']}


def seed_number(i):
    digest=hashlib.sha256(f"maple-boss-benchmark:{7244183+i}".encode("ascii")).digest()
    return 1+int.from_bytes(digest[:8],"big")%2147483646


def holdout(root, baseline_only):
    indexes=range(443,446)
    seeds=[seed_number(i) for i in indexes]
    training={seed_number(i) for i in range(420,423)}
    assert len(set(seeds))==3 and not training.intersection(seeds)
    for party in ("solo","ayaka"):
        with gzip.open(root/f"{party}-jump-r18-d15.jsonl.gz","rt",encoding="utf8") as f:
            assert {json.loads(line)["seed"] for line in f}==training
    output={"trainingSeeds":sorted(training),"holdoutSeeds":dict(zip(indexes,seeds)),"stages":{},"pairs":[]}
    previous={}
    for hp,folder in ((249000,"holdout249000"),(182000,"paired182000")):
        if baseline_only and hp==182000:break
        stage={"files":{},"samples":[],"cells":{},"parties":{}}
        for party,reaction,lag in itertools.product(("solo","ayaka"),(15,24),(0,15,30)):
            name=f"{party}-jump-holdout-r{reaction}-d{lag}.jsonl.gz"
            path=root/folder/name
            with gzip.open(path,"rt",encoding="utf8") as f:
                samples=[json.loads(line) for line in f]
            assert [d["seed"] for d in samples]==seeds
            stage["files"][name]=hashlib.sha256(path.read_bytes()).hexdigest()
            results=[]
            for i,d in enumerate(samples):
                r=d["result"];setup=d["setup"];t=r["terminalState"];seed=seeds[i];key=(party,reaction,lag,seed)
                assert d["gameBuild"]=="37dd35fd0c45cc352426ae9fc2fd3c92d741308a" and d["variant"]=="p2"
                assert d["sources"]["diagnostic/beidou-party"]==party
                assert d["sources"]["diagnostic/beidou-hp"]==str(hp)
                assert (r["party"],r["reaction"],r["lag"],r["seed"],r["skill"],r["gear"])==(party,reaction,lag,seed,"expert","ahead")
                assert r["opening"]["bossHp"]==setup["bossHp"]==hp and setup["actors"]==[[570,992],[235,730]]
                assert (r["opening"]["heroHp"],r["opening"]["allyHp"])==(992,0 if party=="solo" else 730)
                assert -0.01 <= r["elapsedTicks"]-r["simulatedSeconds"]*60 <= 2.01
                m=metric(d);m.update(party=party,seedIndex=443+i,simulatedSeconds=round(r["simulatedSeconds"],6),coreDamage=hp-r["bossHp"])
                if r["outcome"]=="win":
                    assert t["status"]=="clear" and r["bossHp"]==0 and t["remaining"]>0
                    end="clear"
                elif t["remaining"]==0:
                    assert t["status"]=="failed" and r["elapsedTicks"]==10800 and t["returns"]==t["initialReturns"] and r["bossHp"]>0
                    end="time_limit"
                else:
                    assert t["status"]=="failed" and t["remaining"]>0 and t["returns"]>t["initialReturns"] and r["bossHp"]>0
                    end="defeat_before_limit"
                m["terminalClass"]=end;results.append(m);stage["samples"].append(m)
                if hp==249000:
                    previous[key]=d
                else:
                    orig=previous[key];old=orig["result"]
                    assert {k for k in orig["sources"]|d["sources"] if orig["sources"].get(k)!=d["sources"].get(k)}=={"diagnostic/beidou-hp"}
                    assert {k for k in orig["setup"]|setup if orig["setup"].get(k)!=setup.get(k)}=={"bossHp"}
                    firstExcludedTick=min(r["elapsedTicks"],old["elapsedTicks"])-3
                    stable={}
                    for field,timekey in (("damageEvents","at"),("hurtEvents","t")):
                        a=[e for e in old[field] if round(60*e[timekey])<firstExcludedTick]
                        b=[e for e in r[field] if round(60*e[timekey])<firstExcludedTick]
                        stable[field]={"original":len(a),"candidate":len(b),"identical":a==b}
                    assert all(x["identical"] for x in stable.values()), (key,stable)
                    output["pairs"].append(dict(party=party,reaction=reaction,lag=lag,seed=seed,originalRemainingHP=old["bossHp"],predictedClear=old["bossHp"]<=67000,observed=end,compareBeforeTick=firstExcludedTick,eventPrefixes=stable))
            stage["cells"][f"{party}/{reaction}+{lag}"]=dict(Counter(m["terminalClass"] for m in results))
        for party in ("solo","ayaka"):
            subset=[r for r in stage["samples"] if r["party"]==party]
            stage["parties"][party]=dict(Counter(r["terminalClass"] for r in subset))
        assert len(stage["samples"])==36 and len(stage["files"])==12
        output["stages"][hp]=stage
    dest=root/("holdout249000-summary.json" if baseline_only else "paired182000-summary.json")
    dest.write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    print({hp:v["parties"] for hp,v in output["stages"].items()})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--holdout',choices=('baseline','paired'))
    args=p.parse_args()
    if args.holdout:
        holdout(args.directory,args.holdout=='baseline');return
    groups={}
    initial=None
    for f in sorted(args.directory.glob('*.jsonl.gz')):
        with gzip.open(f,'rt',encoding='utf8') as stream:
            trial=[json.loads(line) for line in stream]
        assert len(trial)==3
        if initial is None:initial=trial[0]
        for row in trial:
            assert row['gameBuild']==initial['gameBuild'] and row['setup']['bossHp']==249000
            assert row['setup']['actors']==[[570,992],[235,730]] and row['result']['gear']=='ahead'
            assert sorted(x['id'] for x in row['setup']['artifacts'])==sorted(x['id'] for x in initial['setup']['artifacts'])
        rows=[metric(t) for t in trial]
        group=f.name.removesuffix('.jsonl.gz')
        groups[group]={'samples':rows,'outcomes':dict(Counter(r['end'] for r in rows)),
                       'causes':dict(Counter(r['cause'] for r in rows)),'medianSeconds':median(r['seconds'] for r in rows)}
    for party in ('solo','ayaka'):
        seed_lists=[[row['seed'] for row in groups[party+mode+'-r18-d15']['samples']] for mode in ('','-dash','-jump')]
        assert seed_lists[0]==seed_lists[1]==seed_lists[2]
    (args.directory/'comparison.json').write_text(json.dumps(groups,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print([(k,v['outcomes'],v['medianSeconds'],v['causes']) for k,v in groups.items()])


if __name__=='__main__':main()
