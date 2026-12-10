"""Pair 137k/110k Surveyor fights and summarize independent 80k Web trials."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import median


def read(path):
    with gzip.open(path,'rt',encoding='utf8') as data:
        trials=[json.loads(line) for line in data]
    assert len(trials)==4 and len({row['seed'] for row in trials})==4
    return sorted(trials,key=lambda r:r['seed'])


def metric(records):
    wins=[r['seconds'] for r in records if r['outcome']=='win']
    return {'outcomes':dict(Counter(r['outcome'] for r in records)),
            'winsOver480':sum(s>480 for s in wins),
            'allRunningPast480':sum(r['seconds']>480 for r in records),
            'medianWinSeconds':round(median(wins),2) if wins else None,
            'minMaxWinSeconds':[min(wins),max(wins)] if wins else None}


def scan(root,hp,reactions,lags=(0,15,30)):
    result={}
    for reaction in reactions:
        for lag in lags:
            key=f'r{reaction}-d{lag}'
            rows=read(root/(key+'.jsonl.gz'))
            summary=[]
            for row in rows:
                r=row['result']
                assert row['setup']['bossHp']==hp
                assert (r['reaction'],r['lag'])==(reaction,lag)
                assert r['columnLog'] and all(e['decision']-e['firstScreen']>=reaction for e in r['columnLog'])
                assert all(e['arrives']==e['press']+lag for e in r['columnLog'] if e['press'] is not None)
                summary.append(dict(seed=row['seed'],outcome=r['outcome'],seconds=round(r['elapsedTicks']/60,3),
                                    bossHp=r['bossHp'],actorHp=r['actorHp'],cause=r['deathCause']))
            result[key]={'trials':summary,**metric(summary)}
    return result


def check_pair(old,new):
    for path in old.glob('*.jsonl.gz'):
        if not (new/path.name).is_file():
            continue
        for a,b in zip(read(path),read(new/path.name),strict=True):
            for key in ('seed','gameBuild','boss','skill','variant'):
                assert a[key]==b[key],(key,a['seed'])
            for key,ignored in [('sources','diagnostic/surveyor-hp'),('setup','bossHp')]:
                assert {k:v for k,v in a[key].items() if k!=ignored}=={k:v for k,v in b[key].items() if k!=ignored}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    args=p.parse_args()
    d=args.directory
    check_pair(d/'column',d/'hp110000')
    data={137000:scan(d/'column',137000,(15,24)),
          110000:scan(d/'hp110000',110000,(15,24))}
    if (d/'hp80000').is_dir():
        data[80000]=scan(d/'hp80000',80000,(15,18,21,24))
        calibration={r['seed'] for v in data[110000].values() for r in v['trials']}
        holdout={r['seed'] for v in data[80000].values() for r in v['trials']}
        assert calibration.isdisjoint(holdout)
    if (d/'hp60000').is_dir():
        lags=(0,15,30) if (d/'hp60000/r24-d30.jsonl.gz').exists() else (0,)
        data[60000]=scan(d/'hp60000',60000,(15,24),lags)
        check_pair(d/'hp80000',d/'hp60000')
    summary={hp:metric([r for v in groups.values() for r in v['trials']]) for hp,groups in data.items()}
    (d/'hp-comparison.json').write_text(json.dumps({'summary':summary,'conditions':data},indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(summary)


if __name__=='__main__':
    main()
