"""Verify the 15–24 tick reaction stream and score paired Surveyor encounters."""
import argparse
from bisect import bisect_right
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from statistics import median
from summarize_p2_boss_web import wilson


COHORTS = [('regular-60000','regular',60000),('regular-80000','regular',80000),('expert-60000','expert',60000)]


def seeds():
    return [1 + int.from_bytes(hashlib.sha256(f'maple-boss-benchmark:{7244183+i}'.encode()).digest()[:8],'big') % 2147483646
            for i in range(825,833)]


def phase_output(result):
    # Use the first *visible* new-phase move. The preceding transition counts
    # toward the prior phase in every cohort.
    starts=[(0., 'meter')]
    for card,label in [('TS04','pendulum'),('TS07','drain')]:
        first=next((t/60 for t,move,_ in result['phases'] if move==card),None)
        if first is not None:
            starts.append((first,label))
    end=result['elapsedTicks']/60
    output={label:{'seconds':round((starts[i+1][0] if i+1<len(starts) else end)-t,3),
                   'damageBySkill':Counter(),'hurtBySkill':Counter()} for i,(t,label) in enumerate(starts)}
    def label_at(time):
        return next(label for first,label in reversed(starts) if first<=time)
    for event in result['damageEvents']:
        if event['target']==99000001:
            output[label_at(event['at'])]['damageBySkill'][f"{event['actor']}/{event['skill']}"]+=event['amount']
    for event in result['hurtEvents']:
        output[label_at(event['t'])]['hurtBySkill'][event['sourceSkill']]+=1
    dealt=sum(sum(row['damageBySkill'].values()) for row in output.values())
    assert dealt==sum(dmg for key,dmg in result['outgoing'].items() if key.endswith('/99000001'))
    return output


def inspect(record, skill, hp, lag):
    r = record['result']
    assert record['boss']=='tide-surveyor' and record['variant']=='p2'
    assert record['setup']['actors']==[[153,426],[93,390]] and record['setup']['bossHp']==hp
    assert r['reaction']=='per-cast' and r['lag']==lag
    assert record['skill']==r['skill']==skill and r['decisionTicks']=={'regular':21,'expert':12}[skill]
    # Independently reproduce the unsigned 32-bit generator used for visible casts.
    state = (record['seed'] ^ 0x41c64e6d) & 0xffffffff
    starts, delays, casts = [], [], set()
    for cue in r['reactionCurve']:
        state=(1664525*state+1013904223) & 0xffffffff
        assert cue['delay']==(15,18,21,24)[state>>30]
        key=(cue['move'],cue['tick']-cue['castTick'])
        assert key not in casts and (not starts or cue['tick']>starts[-1])
        casts.add(key)
        starts.append(cue['tick'])
        delays.append(cue['delay'])
    assert starts
    def delay_at(tick):
        i=bisect_right(starts,tick)-1
        return delays[i] if i>=0 else 24

    for seen,decision,delivery,*_ in r['visualSamples']:
        assert decision-seen>=delay_at(seen) and delivery==decision+lag
    for cue in r['columnLog']:
        assert cue['decision']-cue['firstScreen']>=delay_at(cue['firstScreen'])
        if cue['press'] is not None:
            assert cue['press']>=cue['decision'] and cue['arrives']==cue['press']+lag
    for cue in r['pulseLog']:
        if cue['press'] is not None:
            assert cue['press']-cue['seen']>=delay_at(cue['seen']) and cue['arrival']==cue['press']+lag
    end=r['terminalState']
    if r['outcome']=='loss':
        assert end['returns']>end['initialReturns'] or max(r['actorHp'])==0
    elif r['outcome']=='win':
        assert r['bossHp']==0
    else:
        assert r['outcome']=='timeout' and r['elapsedTicks']>=600*60
    fatal=(r['deathCause'] or {}).get('lastObservedHurt') or {}
    return {'seed':record['seed'],'end':r['outcome'],'seconds':r['elapsedTicks']/60,
            'lastAttackOnLoss':fatal.get('sourceSkill'),'endingDisplayedHp':r['actorHp'],
            'bossHp':r['bossHp'],'partnerControlledFrames':r['partnerControlledSamples'],
            'reactionCounts':dict(Counter(delays)), 'firstDelays':delays[:8],
            'visualDecisionsChecked':len(r['visualSamples']),
            'visiblePhaseOutput':phase_output(r),
            'hurtByMove':dict(Counter(e['sourceSkill'] for e in r['hurtEvents']))}


def group(rows):
    elapsed=[r['seconds'] for r in rows if r['end']=='win']
    phases={}
    for key in ('meter','pendulum','drain'):
        seen=[r['visiblePhaseOutput'][key] for r in rows if key in r['visiblePhaseOutput']]
        if not seen:
            continue
        seconds=sum(x['seconds'] for x in seen)
        damage=sum((x['damageBySkill'] for x in seen),Counter())
        hurts=sum((x['hurtBySkill'] for x in seen),Counter())
        phases[key]={'reached':len(seen),'observedSeconds':round(seconds,3),
                     'damagePerSecondByActorSkill':{k:round(amount/seconds,2) for k,amount in sorted(damage.items())},
                     'partyDps':round(sum(damage.values())/seconds,2),'receivedBySkill':hurts}
    return {'outcomes':dict(Counter(r['end'] for r in rows)),'visiblePhases':phases,
            'winWilson95':wilson(len(elapsed),len(rows)),
            'medianWinSeconds':median(elapsed) if elapsed else None,
            'winRange':[min(elapsed),max(elapsed)] if elapsed else [],
            'winsAbove480':sum(t>480 for t in elapsed),
            'allEndsAbove480':sum(r['seconds']>480 for r in rows),
            'lastAttacksOnLoss':dict(Counter(r['lastAttackOnLoss'] for r in rows if r['end']=='loss'))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    target=seeds()
    conditions={}
    matched={}
    for name,skill,hp in COHORTS:
        conditions[name]={}
        for lag in (0,15,30):
            with gzip.open(args.directory/name/f'd{lag}.jsonl.gz','rt',encoding='utf8') as stream:
                records=[json.loads(line) for line in stream]
            assert [r['seed'] for r in records]==target
            rows=[]
            for record in records:
                row=inspect(record,skill,hp,lag)
                reference=matched.setdefault((lag,row['seed']),record)
                for key in ('sources','setup'):
                    drop='diagnostic/surveyor-hp' if key=='sources' else 'bossHp'
                    assert {k:v for k,v in reference[key].items() if k!=drop}=={k:v for k,v in record[key].items() if k!=drop}
                assert record['gameBuild']==reference['gameBuild']
                assert row['firstDelays']==[c['delay'] for c in reference['result']['reactionCurve'][:8]]
                rows.append(row)
            conditions[name][str(lag)]={'trials':rows,**group(rows)}
    result={'seedIndices':list(range(825,833)),'conditions':conditions}
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for name,groups in conditions.items():
        print(name,[(lag,data['outcomes'],data['medianWinSeconds']) for lag,data in groups.items()])


if __name__=='__main__':
    main()
