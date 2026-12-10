"""Record visible warning latency and ordinary switch-to-hit delays on the Loom."""
import collections, gzip, json, statistics
from pathlib import Path
from loom_overtime import OUT
CORE=99000002
PARTS=(99000003,99000004)
def med(values):
    return statistics.median(values) if values else None
def row(path):
    record=json.loads(gzip.decompress(path.read_bytes()))
    result=record['result'];profile=result['timingProfile'];events=result['damageEvents']
    cues=result['responseLog']
    assert all(z['due']==z['show']+profile['reaction']+profile['delay'] for z in cues)
    assert all(z['firstInput'] is None or z['firstInput']>=z['due'] for z in cues)
    switches=result['loomTargets'];hp=record['actualBossHP']
    values=collections.defaultdict(list);unhit=collections.Counter()
    for i,(tick,key,ax,tx) in enumerate(switches):
        target=CORE if key=='core' else key
        if target not in (*PARTS,CORE):continue
        until=switches[i+1][0] if i+1<len(switches) else result['elapsedTicks']+1
        hits=[round(e['at']*60) for e in events if e['actor']==1 and e['target']==target and tick<=round(e['at']*60)<until]
        if hits:values[str(target)].append(min(hits)-tick)
        else:unhit[str(target)]+=1
    byTarget=collections.Counter();byActor=collections.Counter()
    for e in events:
        byTarget[e['target']]+=e['amount']
        if e['target']==CORE:byActor[e['actor']]+=e['amount']
    opened=sum(k=='core' for t,k,*_ in switches)
    if result['outcome']=='win':
        assert byTarget[CORE]==hp and result['bossHp']==0 and result['terminalState']['phase']=='respawn'
    return dict(file=path.relative_to(OUT).as_posix(),seed=result['seed'],gear=result['gear'],party=result['party'],reaction=profile['reaction'],
        inputDelay=profile['delay'],hp=hp,outcome=result['outcome'],seconds=round(result['simulatedSeconds'],3),remainingBossHP=result['bossHp'],
        actorHP=result['actorHp'],deathCause=result['deathCause'],hurtEvents=len(result['hurtEvents']),moveHurt=dict(collections.Counter(v.get('sourceSkill') or v.get('observedMove') for v in result['hurtEvents'])),
        cueCount=len(cues),cueMoves=dict(collections.Counter(z['move'] for z in cues)),movesExecuted=dict(collections.Counter(z['action'] for z in cues if z['action'])),
        appliedAfterDueTicks=sorted(set(z['firstInput']-z['due'] for z in cues if z['firstInput'] is not None)),
        escapeBeforeActive=sum(z['firstSafe'] is not None and z['firstActive'] is not None and z['firstSafe']<z['firstActive'] for z in cues),
        coreOpenings=opened,damageByTarget=byTarget,coreDamageByActor=byActor,medianFirstHeroHitAfterTargetTicks={k:med(v) for k,v in values.items()},targetWindowsWithoutHeroHit=unhit,
        motionTrace=result['hpMoveTraceSha256'])
def main():
    folder=OUT/'visible-walk'
    a=[row(p) for p in sorted(folder.glob('*/*.json.gz'))]
    (folder/'summary.json').write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print([(r['party'],r['reaction'],r['inputDelay'],r['hp'],r['outcome'],r['seconds']) for r in a])
if __name__=='__main__':main()
