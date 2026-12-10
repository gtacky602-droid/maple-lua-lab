"""Compare every submitted collision box and boss-layer command count across two Web controller sources."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from audit_boss_geometry import ROOT,read,rectangles,runtime
from audit_azhdaha_geometry import START,instrument

def render(spec,ref):
    path='weekly-azhdaha.lua'
    src=subprocess.check_output(['git','show',ref+':'+path],cwd=ROOT).decode() if ref else (ROOT/path).read_text(encoding='utf8')
    lua,core=runtime()
    fixture=START.replace('return t,s._azHits,f._azDamage,f._azWarning','return t,s._azHits,#f.draws,a.hp')
    start=lua.eval(fixture)(core,lua.execute(instrument(src)))
    data={}
    for move in spec['moves']:
        for side in (-1,1):
            step,lo,hi=start(lua.table_from(spec,recursive=True),move,side)
            rows=[]
            for tick in range(lo,hi+1):
                t,hits,num,hp=step(tick)
                assert t==tick
                rows.append((rectangles(hits),num,hp))
            data[move,side]=rows
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--before',required=True);p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    spec=next(row for row in read('weekly-boss-spawns.json')['weeklyBosses'] if row['controller']=='azhdaha')
    before,after=render(spec,args.before),render(spec,None)
    receipt=[]
    for (move,side),old in before.items():
        new=after[move,side]
        assert len(old)==len(new)
        assert all(a[0]==b[0] and a[2]==b[2] for a,b in zip(old,new)),(move,side)
        receipt.append(dict(move=move,side=side,frames=len(old),
            hp_and_geometry_sha256=hashlib.sha256(json.dumps([(r[0],r[2]) for r in new]).encode()).hexdigest(),
            max_command_delta=max(b[1]-a[1] for a,b in zip(old,new)),min_command_delta=min(b[1]-a[1] for a,b in zip(old,new))))
    assert max(r['max_command_delta'] for r in receipt)<=0
    args.out.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
