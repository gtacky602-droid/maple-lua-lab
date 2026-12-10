"""Identify outcomes, elapsed time and observed decisions for the same Beidou combat seeds."""
import argparse
from collections import Counter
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


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    args=p.parse_args()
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
