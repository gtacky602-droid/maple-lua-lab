"""Compare the two visible Surveyor stripes with the matched pulse-only Web trials."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import median


def read(path):
    with gzip.open(path, 'rt', encoding='utf8') as data:
        return [json.loads(line) for line in data]


def surveyor_trials(root):
    rows = []
    for reaction in (15, 24):
        for lag in (0, 15, 30):
            name = f'r{reaction}-d{lag}.jsonl.gz'
            parents = read(root / 'visible-pulse' / name)
            probes = read(root / 'column' / name)
            assert len(parents) == len(probes) == 4
            samples = []
            for old, new in zip(parents, probes, strict=True):
                assert old['seed'] == new['seed'] and old['setup'] == new['setup']
                assert old['gameBuild'] == new['gameBuild'] and new['setup']
                stable = {k:v for k,v in old['sources'].items() if not k.startswith('policy/')}
                assert stable == {k:v for k,v in new['sources'].items() if not k.startswith('policy/')}
                pair = []
                for trial in (old['result'], new['result']):
                    assert trial['reaction'] == reaction and trial['lag'] == lag
                    hits = Counter(h.get('sourceSkill', 'unknown') for h in trial['hurtEvents'])
                    pair.append(dict(end=trial['outcome'], seconds=trial['elapsedTicks']/60,
                                     bossHp=trial['bossHp'], actorHp=trial['actorHp'], hits=hits))
                cues = new['result']['columnLog']
                assert cues and all(c['decision']-c['firstScreen']>=reaction for c in cues)
                dodges = [c for c in cues if c['press'] is not None]
                assert all(c['press']>=c['decision'] and c['arrives']==c['press']+lag for c in dodges)
                samples.append(dict(seed=new['seed'], before=pair[0], after=pair[1],
                                    visibleStripes=len(cues), dodgeInputs=len(dodges)))
            group=dict(reaction=reaction,lag=lag,samples=samples)
            for policy in ('before','after'):
                records=[r[policy] for r in samples]
                counts=Counter(r['end'] for r in records)
                hits=sum((Counter(r['hits']) for r in records),Counter())
                times={outcome:median(r['seconds'] for r in records if r['end']==outcome) for outcome in counts}
                group[policy]=dict(outcomes=counts, medianSecondsByOutcome=times, hits=hits)
            rows.append(group)
    return rows


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    rows=surveyor_trials(args.directory)
    (args.directory/'column-comparison.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    for row in rows:
        print(row['reaction'],row['lag'],[(g['outcomes'],g['medianSecondsByOutcome'],g['hits'].get('TS01',0),g['hits'].get('TS02',0)) for g in (row['before'],row['after'])])
