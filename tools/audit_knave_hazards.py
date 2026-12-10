"""Audit The Knave at 60 Hz: scythe boxes, projectile centers, glyphs and interrupt."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from audit_boss_geometry import ROOT,read
from audit_hazard_intervals import measure
from audit_packed_roar import load_engine
from runtime import runtime

def main():
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--packed',type=Path);p.add_argument('--overlay',type=Path)
    p.add_argument('--original',action='store_true');args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    if args.packed:
        lua,ctx=load_engine(args.packed,args.overlay or args.packed)
        core=ctx.C
        controller=ctx.modules['weekly-knave']()
        spec=next(v for v in ctx.refs[547].values() if v.controller=='knave')
    else:
        lua,core=runtime()
        src=subprocess.check_output(['git','show','d494291e:weekly-knave.lua'],cwd=ROOT) if args.original else (ROOT/'weekly-knave.lua').read_bytes()
        controller=lua.execute(src)
        spec=lua.table_from(next(v for v in read('weekly-boss-spawns.json')['weeklyBosses'] if v['controller']=='knave'),recursive=True)
    probe=lua.execute((ROOT/'tools/audit_knave_hazards.lua').read_bytes())
    rows={}
    for key in sorted(spec.moves):
        for variant in {'WK10':['circle','cross'],'WK15':['normal','interrupted']}.get(key,['normal']):
            for direction in (-1,1):
                name=f'{key}-{variant}-'+('L' if direction<0 else 'R')
                row=measure(probe(core,controller,spec,key,direction,variant,bool(args.packed)),args.out,name)
                if key in ('WK07','WK11','WK17') or variant=='interrupted':assert not row['hits'],name
                else:assert row['hits'],name
                rows[name]=row
    result={'columns':['tick','invisibleAreaPx','visualOnlyAreaPx','invisibleDistancePx','visualOnlyDistancePx'],'cases':rows}
    if args.packed:result['stageSHA256']=hashlib.sha256(next(args.packed.parents[3].glob('*.gil')).read_bytes()).hexdigest()
    (args.out/'results.json').write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
    print(len(rows),sum(r['ticks'] for r in rows.values()),sum(len(r['failedTicks']) for r in rows.values()))
    assert args.original or not any(row['failedTicks'] for row in rows.values())
if __name__=='__main__':main()
