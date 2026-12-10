"""Read the original 415 hashed attempts, preserving each input policy and seed."""
import csv
import gzip
import hashlib
import json
import zipfile
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'evidence/p2-fatal-attribution'
WEEK=ROOT/'evidence/p2-weekly-expansion'
STYG=ROOT/'evidence/p2-stygian-expansion'
FORMAL=Path('C:/Users/tacky/Documents/genshin/outputs/maple-p2-boss-web-37dd35fd')

@lru_cache(maxsize=32)
def records(path):
    packed=path.read_bytes()
    data=gzip.decompress(packed)
    attempts=([json.loads(line) for line in data.splitlines() if line] if path.name.endswith('jsonl.gz') else [json.loads(data)])
    return hashlib.sha256(packed).hexdigest(),{r['result']['seed']:r for r in attempts}

def prior(result):
    reason=result['deathCause'] or {}
    if reason.get('reason')=='apep-heart-defense-failed':return reason['reason']
    if result['actorHp']==[0,0] and reason.get('sourceSkill'):return reason['sourceSkill']
    last=(result['hurtEvents'] or [{}])[-1]
    if last.get('sourceSkill') and any(e['kind']=='return' and 0<=e['t']-last['t']<=2/60+1e-6 for e in result.get('terminalEvents',[])):
        return last['sourceSkill']
    return ''

def trials():
    for row in map(json.loads,gzip.open(WEEK/'trials.jsonl.gz','rt',encoding='utf8')):
        path=Path(row['source']);sha,group=records(path);assert sha==row['sha256']
        raw=group[row['seed']];r=raw['result']
        yield dict(key=f"{row['controller']}-{r['skill']}-{r['gear']}-{r['party']}-{r['seed']}",boss=row['controller'],mode='weekly',prior=row['deathCause'],path=str(path),sha=sha,policy=row['sourcePolicy'],raw=raw)
    with zipfile.ZipFile(STYG/'new-trials.zip') as z:
        for row in json.loads((STYG/'trials.json').read_bytes()):
            name=row['file'];seed=row['seed']
            if name.endswith('jsonl.gz'):
                sha,group=records(FORMAL/name);raw=group[seed]
            else:
                data=z.read(name);sha=hashlib.sha256(data).hexdigest();raw=json.loads(gzip.decompress(data))
            assert sha==row['sha256']
            r=raw['result']
            yield dict(key=f"{row['boss']}-{row['mode']}-{r['skill']}-{r['gear']}-{r['party']}-{seed}",boss=row['boss'],mode=row['mode'],prior=prior(r),path=name,sha=sha,policy='five-site-default' if name.endswith('jsonl.gz') else 'stygian-default',raw=raw)

if __name__=='__main__':
    all_rows=list(trials())
    assert len({r['key'] for r in all_rows})==415
    unknown=[r for r in all_rows if r['raw']['result']['outcome']=='loss' and not r['prior']]
    cells=list(csv.DictReader((STYG/'all-270-cells.csv').open(encoding='utf-8-sig')))
    assert len(cells)==270 and len(unknown)==sum(int(c['unknownDeaths']) for c in cells)==124
    print(Counter(r['boss'] for r in unknown))

