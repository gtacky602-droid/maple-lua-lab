"""Summarize registered development and held-out seeds, including identical hit sequences."""
import hashlib
import subprocess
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
    # The optimized conversion drops the story graph and draw calls the controller
    # cannot read; a full-frame control is matched on every outcome and event.
    proof=[]
    for test in (OUT/'projection-parity').glob('*.gz'):
        old=json.loads(gzip.decompress((OUT/'trials'/test.name).read_bytes()))
        new=json.loads(gzip.decompress(test.read_bytes()))
        fields=sorted(set(old)-{'game','policySha256','route'})
        assert all(old[k]==new[k] for k in fields)
        proof.append(dict(file=test.name,matchedFields=fields))
    out['projectionParity']=proof
    gameFiles=['weekly-andrius.lua','p2-web-combat.lua','p2_web_trial.py','content/weekly-boss-spawns.json','companions.lua','core.lua','p2-web-growth.lua','artifacts.lua','server.py']
    builds={r['game'] for rows in groups.values() for r in rows}
    pinned={}
    for build in sorted(builds):
        fileHashes={}
        for file in gameFiles:
            if not (ROOT/file).exists():continue
            raw=subprocess.check_output(['git','show',f'{build}:{file}'],cwd=ROOT)
            fileHashes[file]=hashlib.sha256(raw).hexdigest()
        pinned[build]=fileHashes
    out['pinnedGameSources']=pinned
    (OUT/'summary.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
if __name__=='__main__':summarize()
