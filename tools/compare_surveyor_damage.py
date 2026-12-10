"""Compare Surveyor battle endings on identical seeds, changing only enemy damage."""
import argparse
from collections import Counter, defaultdict
import gzip
import json
import math
from pathlib import Path

from compare_surveyor_percast import inspect, group, seeds


def read_rows(path):
    with gzip.open(path,'rt',encoding='utf8') as stream:
        return list(map(json.loads,stream))


def hurt_values(record, moves, feedback, scale):
    by_move=defaultdict(Counter)
    for event in record['result']['hurtEvents']:
        ident=event['sourceSkill']
        card=moves[ident]
        possible={math.floor(scale * card['damage'])}
        if card.get('feedback'):
            possible.add(math.floor(scale*(card['damage']+feedback)))
        if event['amount'] not in possible:
            # Beidou's guard halves a hit and her thunder shield (18% of max HP) absorbs part of one.
            # Only the controlled companion may show such a smaller, non-zero value.
            assert event['actor']==2 and 0<event['amount']<max(possible),(ident,event,possible)
            by_move[ident+'/beidou-mitigated'][event['amount']]+=1
            continue
        by_move[ident][event['amount']]+=1
    return by_move


def compare(old_root,new_root,spec):
    result={}
    for skill in ('regular','expert'):
        for lag in (0,15,30):
            prior=read_rows(old_root/(skill+'-60000')/f'd{lag}.jsonl.gz')
            trial=read_rows(new_root/skill/f'd{lag}.jsonl.gz')
            assert [r['seed'] for r in trial]==[r['seed'] for r in prior]==seeds()
            paired=[]
            for a,b in zip(prior,trial):
                assert a['setup']==b['setup'] and a['gameBuild']==b['gameBuild']
                meta=dict(b['sources'])
                assert meta.pop('diagnostic/surveyor-damage-scale')=='2.2' and meta==a['sources']
                rows=[]
                for rec,scale in ((a,2.94),(b,2.2)):
                    inspected=inspect(rec,skill,60000,lag)
                    inspected['observedHitValues']=hurt_values(rec,spec['moves'],spec['feedbackDamage'],scale)
                    rows.append(inspected)
                assert rows[0]['firstDelays']==rows[1]['firstDelays']
                paired.append(dict(seed=a['seed'],original=rows[0],reduced=rows[1]))
            result[f'{skill}-d{lag}']={'original':group([r['original'] for r in paired]),
                                      'reduced':group([r['reduced'] for r in paired]),
                                      'endChanges':Counter((r['original']['end']+'/'+r['reduced']['end']) for r in paired),
                                      'trials':paired}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('original','reduced','out'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    file=Path(__file__).resolve().parents[1]/'content/weekly-boss-spawns.json'
    spec=next(b for b in json.loads(file.read_bytes())['weeklyBosses'] if b['id']=='original-tide-surveyor')
    data=compare(args.original,args.reduced,spec)
    args.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for cell,row in data.items():
        print(cell,row['original']['outcomes'],row['reduced']['outcomes'],row['reduced']['medianWinSeconds'])
