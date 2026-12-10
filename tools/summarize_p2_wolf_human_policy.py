"""Summarize registered development and held-out seeds, including identical hit sequences."""
import gzip
import json
import statistics
from collections import Counter,defaultdict
from pathlib import Path
from summarize_andrius_holdout import wilson

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'evidence/p2-wolf-human-policy'
def summarize():
    groups=defaultdict(list)
    for path in sorted((OUT/'trials').glob('*.json.gz')):
        row=json.loads(gzip.decompress(path.read_bytes()))
        assert row['first']['actors']==[[126,369],[75,342]]
        assert all(e['decided']-e['seen']==row['reaction'] for e in row['cues'])
        key=(row.get('route','return'),row['first']['hp'],row['style'],row['reaction'],row['lag'],'development' if row['index']==1850 else 'holdout')
        groups[key].append(row)
    entries=[]
    for key,rows in sorted(groups.items()):
        outcomes=Counter(r['end'] for r in rows)
        n=len(rows)
        times=[r['tick']/60 for r in rows if r['end']=='win']
        def number(field):
            return statistics.mean(field)
        seqs=set(tuple((e['actor'],e['source'],e['t']) for e in r['taken']) for r in rows)
        wall=sum(r['tick']/60 for r in rows)
        entries.append(dict(zip(('route','bossHp','style','reaction','inputLag','cohort'),key),n=n,
            seedIndices=[r['index'] for r in rows],wins=outcomes['win'],losses=outcomes['loss'],censored=outcomes['censored'],
            win95=wilson(outcomes['win'],n),meanWinSeconds=number(times) if times else None,meanElapsed=wall/n,
            causes=dict(Counter(r['cause'] for r in rows if r['cause'])),meanRemaining=number(r['bossHP'] for r in rows),
            distinctDamageTraces=len(seqs),shareOnUpper=number(r['usage'].get('upper',0)/(r['usage'].get('upper',0)+r['usage']['ground']) for r in rows),
            meanDps=sum(sum(r['damage'].values()) for r in rows)/wall,meanReceived=sum(sum(e['v'] for e in r['taken']) for r in rows)/wall,
            firstCue=[{k:e[k] for k in ('seen','decided','move')} for e in rows[0]['cues'][:1]]))
    proposal=json.loads((ROOT/'evidence/p2-web-five/proposals.json').read_bytes())
    out=dict(modelRun=proposal['modelRun'],model=proposal['weekly'],rows=entries,realGame=False)
    (OUT/'summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
if __name__=='__main__':summarize()
