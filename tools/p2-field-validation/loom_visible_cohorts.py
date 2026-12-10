"""Validate selection for the smaller-HP pairs and break down the fixed 36 baselines."""
import collections,json,statistics
from pathlib import Path
from loom_overtime import OUT
from loom_visible_matrix import SEEDS
from loom_visible_summary import main as refresh
def main():
    refresh()
    root=OUT/'visible-walk'
    rows=json.loads((root/'summary.json').read_bytes())
    byHp=collections.defaultdict(dict)
    for r in rows:
        cell=r['party'],r['reaction'],r['inputDelay'],r['seed']
        assert cell not in byHp[r['hp']]
        byHp[r['hp']][cell]=r
    common=byHp[253600]
    assert set(common)=={(p,m,d,s) for p in ('solo','beidou') for m in (15,24) for d in (0,15,30) for s in SEEDS}
    for hp,parent in ((228240,253600),(177520,228240)):
        assert set(byHp[hp])=={k for k,v in byHp[parent].items() if v['seconds']>480}
    def group(items):
        wins=[r['seconds'] for r in items if r['outcome']=='win']
        return dict(trials=len(items),outcomes=dict(collections.Counter(r['outcome'] for r in items)),
                    over480=sum(r['seconds']>480 for r in items),winningSeconds=[min(wins),statistics.median(wins),max(wins)] if wins else None)
    matrix={}
    for hp,data in byHp.items():
        matrix[hp]={}
        for party in ('solo','beidou'):
            v=[r for r in data.values() if r['party']==party]
            if not v:continue
            matrix[hp][party]=dict(overall=group(v),inputs={f'{a}+{b}':group(w) for a in (15,24) for b in (0,15,30) if (w:=[x for x in v if x['reaction']==a and x['inputDelay']==b])})
    paired=[dict(party=p,reaction=a,inputDelay=b,seed=s,observations=[dict(hp=h,outcome=r['outcome'],seconds=r['seconds'],bossHP=r['remainingBossHP']) for h,group_ in sorted(byHp.items(),reverse=True) if (r:=group_.get((p,a,b,s)))]) for p,a,b,s in sorted(common)]
    (root/'cohorts.json').write_text(json.dumps(dict(matrix=matrix,paired=paired),indent=2)+'\n',encoding='utf8')
    for hp,v in matrix.items():print(hp, {k:r['overall'] for k,r in v.items()})
if __name__=='__main__':main()
