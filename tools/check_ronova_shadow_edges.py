"""Sample the three final-verdict shadow pickups at their horizontal and vertical limits."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experience import LEVELS
from runtime import native,runtime
from audit_ronova_order19 import stage

def main(gils):
    vm,C=runtime()
    envs=[(vm,C,None,None)]+[stage(p) for p in gils]
    source=(ROOT/'tools/probe_ronova_shadow_edges.lua').read_text('utf8')
    results=[]
    for vm,C,*_ in envs:
        probe=vm.execute(source)
        rows=[]
        for slot in (1,2,3):
            for dx,dy in [(n,32) for n in (-24.01,-24,-23.99,23.99,24,24.01)]+[(0,n) for n in (-.01,0,.01,67.99,68,68.01)]:
                row=native(probe(C,LEVELS[199]['maple_reference_total_exp_to_reach'],slot,dx,dy))
                assert row['t']==252 and row['taken']==(abs(row['actorX']-row['x'])<=24 and 0<=row['actorY']-row['y']<=68),(slot,dx,dy,row)
                assert row['lifeGain']==(row['value'] if row['taken'] else 0)
                rows.append(dict(slot=slot,dx=dx,dy=dy,**row))
        results.append(rows)
    assert results[0]==results[1]==results[2]
    out=ROOT/'evidence/boss-geometry/ronova-finale/shadow-edges.json'
    out.write_text(json.dumps({'sources':['web',*[p.stem for p in gils]],'samples':results[0]},indent=2)+'\n','utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('gils',nargs=2,type=Path)
    main(p.parse_args().gils)
