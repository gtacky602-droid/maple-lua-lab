"""Compare Farka solo with Ayaka under the same seed, display and timing."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from compare_p2_farka_display import observed
from score_farka_r510 import score


def compare(solo_root, duo_root):
    solo = score(solo_root, 'solo')
    duo = score(duo_root, 'ayaka')
    cells = {}
    for label in solo['cells']:
        rows = []
        ends = Counter()
        for index, seed in zip(solo['seedIndices'], solo['seeds']):
            def load(root, party):
                name = root/label/str(index)/f'expert-ahead-{party}.json.gz'
                return json.loads(gzip.decompress(name.read_bytes()))
            a, b = load(solo_root,'solo'), load(duo_root,'ayaka')
            for key in ('setup','driverSha256','farkaDisplay','proposal','sourceSha256','capSeconds'):
                assert a[key] == b[key]
            ra, rb = a['result'], b['result']
            assert ra['seed'] == rb['seed'] == seed and ra['timingProfile'] == rb['timingProfile']
            assert ra['opening']['allyHp'] == 0 and rb['opening']['allyHp'] == 548
            assert not any(e['actor']==2 for e in ra['damageEvents'])
            common = min(ra['elapsedTicks'],rb['elapsedTicks'])/60
            sa, sb = observed(a,common), observed(b,common)
            transition = sa['result']+' / '+sb['result']
            ends[transition] += 1
            rows.append({'seed':seed,'secondsInCommon':common,'solo':sa,'withAyaka':sb})
        cells[label] = {'trials':rows, 'pairedEndings':ends, 'solo':{k:v for k,v in solo['cells'][label].items() if k!='trials'},
                        'withAyaka':{k:v for k,v in duo['cells'][label].items() if k!='trials'}}
    return {'order':'solo / withAyaka','cells':cells}


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('solo', type=Path)
    cli.add_argument('duo', type=Path)
    cli.add_argument('output', type=Path)
    args=cli.parse_args()
    result=compare(args.solo,args.duo)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for cell,row in result['cells'].items():
        print(cell,row['pairedEndings'],row['solo']['medianWinSeconds'],row['withAyaka']['medianWinSeconds'])
