"""Audit every local tick against the contact predicate called by the shipping duel controller."""
import argparse,gzip,json
from pathlib import Path
from audit_beidou_duel import duel,moves
from audit_packed_roar import load_engine
from runtime import ROOT,native
from experience import LEVELS

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('--packed',type=Path);p.add_argument('--overlay',type=Path)
    a=p.parse_args()
    if a.packed:
        vm,ctx=load_engine(a.packed,a.overlay or a.packed);C=ctx.C
        xp=vm.table_from({k:LEVELS[n-1]['maple_reference_total_exp_to_reach'] for k,n in [('normal',30),('extreme',165)]})
        helper=vm.execute((ROOT/'tools/audit_beidou_duel.lua').read_bytes())(C,xp)
        controller=ctx.modules['stygian-beidou']();geom=ctx.modules['stygian-geometry']();spec=ctx.refs[601].beidou
    else:
        vm,C,helper=duel();controller=vm.execute((ROOT/'stygian-beidou.lua').read_bytes());geom=vm.execute((ROOT/'stygian-geometry.lua').read_bytes());spec=vm.table_from(json.loads((ROOT/'content/stygian-matches.json').read_bytes())['matches']['beidou'],recursive=True)
    effects=vm.execute((ROOT/'tools/beidou_effect_rects.lua').read_bytes())
    run=vm.execute((ROOT/'tools/audit_beidou_geometry.lua').read_bytes())(C,helper.start,controller,geom,effects,spec)
    rows={}
    for mode in ['normal','extreme']:
        for key in moves(mode):
            for direction in [-1,1]:
                for edge in [False,True]:
                    rows[f'{mode}/{key}/{direction}/{int(edge)}']=native(run(mode,key,direction,edge))
    a.out.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
    print(len(rows),sum(map(len,rows.values())))
