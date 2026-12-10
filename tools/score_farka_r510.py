"""Score the independent R510 Farka cells by reaction, input lag and ending."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from statistics import median
from collect_farka_r510 import seed_for
from summarize_p2_boss_web import wilson
from compare_p2_farka_display import observed


def score(root, party="ayaka"):
    used=[seed_for(i) for i in range(900,908)]
    assert len(set(used))==8 and set(used).isdisjoint({222497079,88661777})
    cells={}
    reference=None
    for reaction in (15,24):
        for lag in (0,15,30):
            label=f'r{reaction}-d{lag}'
            rows=[]
            for i,seed in enumerate(used,start=900):
                path=root/label/str(i)/f'expert-ahead-{party}.json.gz'
                rec=json.loads(gzip.decompress(path.read_bytes()))
                r=rec['result']
                assert r['seed']==seed and (r['skill'],r['gear'],r['party'])==('expert','ahead',party)
                assert r['opening']['allyHp']==(548 if party=='ayaka' else 0)
                assert r['timingProfile']=={'reaction':reaction,'delay':lag,'policy':'near-edge'}
                assert rec['setup']['actors']==[[380,677],[162,548]] and rec['setup']['bossHp']==259700
                assert rec['setup']['limit']==240 and rec['farkaDisplay']['version']=='r510'
                fixed={k:rec[k] for k in ('driverSha256','sourceSha256','farkaDisplay','setup','proposal','capSeconds')}
                if reference is None:
                    reference=fixed
                assert reference==fixed
                row=observed(rec,r['elapsedTicks']/60)
                row.update(seed=seed,firstHurt=(r['hurtEvents'] or [None])[0])
                rows.append(row)
            counts=Counter(r['result'] for r in rows)
            times=[r['seconds'] for r in rows if r['result']=='win']
            cells[label]={'trials':rows,'outcomes':dict(counts),'count':len(rows),
                          'wilson95':wilson(counts['win'],len(rows)),
                          'medianWinSeconds':median(times) if times else None,
                          'winsOver480':sum(t>480 for t in times),
                          'heroHitsOnFirstStrike':sum(r['firstContact147']['1'] for r in rows)}
    return {'seedIndices':list(range(900,908)),'seeds':used,'cells':cells}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--party',choices=('ayaka','solo'),default='ayaka')
    args=p.parse_args()
    result=score(args.directory,args.party)
    args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print([(key,row['outcomes'],row['medianWinSeconds'],row['wilson95']) for key,row in result['cells'].items()])
