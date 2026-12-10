"""Compare actual damage ledgers and bounded six-tick observations for the 20 paired seeds."""
import csv,gzip,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'evidence/p2-beidou-hp-transfer'
DEST=ROOT/'evidence/p2-beidou-uptime'
HP=249000
LIMIT=10800
BOSS=990002

def tick(e):
    raw=e['at']*60
    assert abs(raw-round(raw))<1e-5
    return round(raw)

def rows(path):
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).splitlines()]

def event_stats(events,end):
    stats=defaultdict(lambda:[0,0])
    for e in events:
        if tick(e)>end:continue
        assert e['target']==BOSS and e['actor'] in (1,2) and e['amount']>=0
        v=stats[e['actor'],e['skill']]
        v[0]+=1;v[1]+=e['amount']
    return stats

def window_stats(result,end):
    periods=result['phases']
    # Phase messages sample every six ticks. A transition observed at t occurred
    # between t-5 and t. Bound uncertain edges instead of labelling hits by the HUD.
    windows=defaultdict(list);last_move=None
    for i,(now,card,phase) in enumerate(periods):
        if now>end:break
        if card in ('quiet','baited','sweep','overhead'):last_move=card
        if phase=='recover':
            bucket={'quiet':'guard-wait-recovery','baited':'guard-hit-recovery','sweep':'ordinary-recovery','overhead':'ordinary-recovery'}[last_move]
        elif phase=='guard':bucket='guard'
        else:continue
        next_tick=periods[i+1][0] if i+1<len(periods) else LIMIT+6
        start_min=max(0,now-5);start_max=now
        stop_min=max(0,min(end,next_tick-5));stop_max=min(end,next_tick)
        if start_min>=end:continue
        windows[bucket].append([start_min,start_max,stop_min,stop_max])
    out={}
    for bucket,spans in windows.items():
        row={'startsObserved':len(spans),'ticksMin':sum(max(0,c-b) for a,b,c,d in spans),'ticksMax':sum(max(0,d-a) for a,b,c,d in spans)}
        for actor in (1,2):
            events=[e for e in result['damageEvents'] if e['actor']==actor and tick(e)<=end]
            for key,intervals in [('Certain',[(b,c) for a,b,c,d in spans]),('Possible',[(a,d) for a,b,c,d in spans])]:
                hits=[e for e in events if any(lo<tick(e)<hi for lo,hi in intervals)] if key=='Certain' else [e for e in events if any(lo<=tick(e)<=hi for lo,hi in intervals)]
                row[f'actor{actor}Hits{key}']=len(hits)
                row[f'actor{actor}Damage{key}']=sum(e['amount'] for e in hits)
        out[bucket]=row
    return out

def summarize():
    DEST.mkdir(exist_ok=True,parents=True)
    skillrows=[];trials=[];pairs=[];sources={};intervals={}
    for batch in [30,260]:
        data={}
        for party in ['solo','duo']:
            p=SRC/f'{party}-{batch}.jsonl.gz'
            sources[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
            data[party]=rows(p)
        for solo,duo in zip(data['solo'],data['duo'],strict=True):
            seed=solo['seed'];assert seed==duo['seed']
            assert solo['setup']['actors']==duo['setup']['actors'] and solo['setup']['artifacts']==duo['setup']['artifacts']
            assert solo['result']['opening']['heroHp']==duo['result']['opening']['heroHp']
            assert solo['result']['opening']['allyHp']==0<duo['result']['opening']['allyHp']
            end_ticks=[]
            for rec in (solo,duo):
                r=rec['result'];win=r['outcome']=='win'
                assert r['opening']['bossHp']==HP and (r['bossHp']==0)==win
                if not win:assert r['terminalState']['status']=='failed' and r['terminalState']['remaining']==0 and r['elapsedTicks']==LIMIT
                end_ticks.append(tick(r['damageEvents'][-1]) if win else LIMIT)
            common=min(end_ticks);pair={'batch':batch,'seed':seed,'commonTicks':common}
            for party,rec,stop in zip(('solo','duo'),(solo,duo),end_ticks,strict=True):
                r=rec['result'];events=r['damageEvents'];assert all(e['target']==BOSS for e in events)
                full=event_stats(events,stop);shared=event_stats(events,common)
                assert sum(v[1] for v in full.values())==HP-r['bossHp']
                assert sum(v[0] for v in full.values())==sum(r['outgoingHits'].values())
                for (actor,skill),v in full.items():
                    assert r['outgoing'][f'{actor}/{skill}/{BOSS}']==v[1] and r['outgoingHits'][f'{actor}/{skill}/{BOSS}']==v[0]
                    skillrows.append(dict(batch=batch,seed=seed,party=party,actor=actor,skill=skill,hits=v[0],damage=v[1],commonHits=shared[actor,skill][0],commonDamage=shared[actor,skill][1]))
                totals=lambda s,who,ix:sum(v[ix] for (actor,skill),v in s.items() if actor==who)
                win=r['outcome']=='win'
                detailed=dict(batch=batch,seed=seed,party=party,win=win,stopTick=stop,endSampleTick=r['elapsedTicks'],remainingBossHP=r['bossHp'],heroDamage=totals(full,1,1),allyDamage=totals(full,2,1),heroHits=totals(full,1,0),allyHits=totals(full,2,0),heroCasts=r['casts'],
                              capacityMin=HP-r['bossHp'],capacityMax=None if win else HP-r['bossHp'],fullWindows=window_stats(r,stop),commonWindows=window_stats(r,common))
                trials.append(detailed)
                for who,actor in [('Hero',1),('Ally',2)]:
                    pair[party+who+'Hits']=totals(shared,actor,0);pair[party+who+'Damage']=totals(shared,actor,1)
                for actor in (1,2):
                    hits=[e for e in events if e['actor']==actor and tick(e)<=common]
                    pair[f'{party}Actor{actor}ActiveHitSeconds']=len({(tick(e)-1)//60 for e in hits})
            pair['heroDamageDelta']=pair['duoHeroDamage']-pair['soloHeroDamage']
            pair['heroHitDelta']=pair['duoHeroHits']-pair['soloHeroHits']
            pair['netDamageDelta']=pair['heroDamageDelta']+pair['duoAllyDamage']
            def base_hits(game):
                return [(tick(e), e["skill"]) for e in game["result"]["damageEvents"]
                        if e["actor"] == 1 and not e["skill"].startswith("reaction:") and tick(e) <= common]
            def prior_phases(game):
                return [row for row in game["result"]["phases"] if row[0] < common]
            pair["identicalHeroBaseHitTicks"] = base_hits(solo) == base_hits(duo)
            pair["identicalPhaseBeforeEnding"] = prior_phases(solo) == prior_phases(duo)
            assert pair["identicalHeroBaseHitTicks"] and pair["identicalPhaseBeforeEnding"]
            pairs.append(pair)
    for name,rs in [('actor-skills',skillrows),('paired-horizons',pairs)]:
        with (DEST/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
    (DEST/'trials.json').write_text(json.dumps(trials,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    by_party={}
    for party in ('solo','duo'):
        rs=[r for r in trials if r['party']==party]
        by_party[party]={'games':len(rs),'wins':sum(r['win'] for r in rs),'endSecondsMedian':median(r['stopTick']/60 for r in rs),'heroDamage':sum(r['heroDamage'] for r in rs),'allyDamage':sum(r['allyDamage'] for r in rs)}
    solo=sorted(r['capacityMin'] for r in trials if r['party']=='solo')
    low,high=solo[-9]+1,solo[-4]
    assert high<HP and sum(v>=high for v in solo)==4 and sum(v>=low for v in solo)==8
    stats={k:{'min':min(p[k] for p in pairs),'median':median(p[k] for p in pairs),'max':max(p[k] for p in pairs),'sum':sum(p[k] for p in pairs)} for k in ('heroDamageDelta','heroHitDelta','netDamageDelta','duoAllyDamage')}
    report=dict(hp=HP,seconds=180,bossEntity=BOSS,sources=sources,byParty=by_party,paired=stats,empiricalSolo20to40HpInclusive=[low,high],
                commonHpBounds={'H<=249000':{'duoWins':[20,20]},'H>249000':{'soloWins':[0,3],'duoWins':[0,20]}},trialCount=40)
    (DEST/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(report)
if __name__=='__main__':summarize()
