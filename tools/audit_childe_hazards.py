"""Audit Childe's real controller at 60 Hz with active flashes and arrow sweep tests."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from audit_boss_geometry import ROOT,compare,overlay,read,rectangles
from audit_packed_roar import load_engine
from runtime import runtime

def span(periods,t):
    if periods and periods[-1][1]==t-1:periods[-1][1]=t
    else:periods.append([t,t])

def measure(replay,out,name):
    t=0;active=[];warnings=[];hit_ticks=[];failed=[];worst=-1;worst_tick=None
    while True:
        frame=replay(t)
        if not frame:break
        hits,draw,warning,total=frame
        h,d=rectangles(hits),rectangles(draw)
        if len(warning):span(warnings,t)
        if h:span(hit_ticks,t)
        if h or d:
            m=compare(h,d)
            error=m['invisible_area_px']+m['visual_only_area_px']
            if error or bool(h)!=bool(d):failed.append(t)
            active.append([t,m['invisible_area_px'],m['visual_only_area_px'],m['invisible_max_distance_px'],m['visual_only_max_distance_px']])
            if error>worst:
                worst=error;worst_tick=t;worst_rects=h,d
        t+=1
    if worst_tick is not None:overlay(out/(name+'.png'),*worst_rects)
    return {'ticks':t,'warnings':warnings,'hits':hit_ticks,'failedTicks':failed,'activeFrames':active,'overlayTick':worst_tick}

def main():
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--packed',type=Path);p.add_argument('--overlay',type=Path)
    p.add_argument('--original',action='store_true');args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    if args.packed:
        lua,ctx=load_engine(args.packed,args.overlay or args.packed)
        core=ctx.C
        controller=ctx.modules['weekly-childe']()
        spec=next(v for v in ctx.refs[547].values() if v.controller=='childe')
    else:
        lua,core=runtime()
        src=subprocess.check_output(['git','show','4f52ee01:weekly-childe.lua'],cwd=ROOT) if args.original else (ROOT/'weekly-childe.lua').read_bytes()
        controller=lua.execute(src)
        spec=lua.table_from(next(v for v in read('weekly-boss-spawns.json')['weeklyBosses'] if v['controller']=='childe'),recursive=True)
    probe=lua.execute((ROOT/'tools/audit_childe_hazards.lua').read_bytes())
    rows={}
    for key in sorted(spec.moves):
        for variant in {'WC04':['close','far'],'WC06':['counter','idle'],'WC10':['marked','clean']}.get(key,['normal']):
            for direction in (-1,1):
                name=f'{key}-{variant}-'+('L' if direction<0 else 'R')
                row=measure(probe(core,controller,spec,key,direction,variant),args.out,name)
                if variant in ('idle','clean'):assert not row['hits'],name
                else:assert row['hits'],name
                rows[name]=row
    result={'columns':['tick','invisibleAreaPx','visualOnlyAreaPx','invisibleDistancePx','visualOnlyDistancePx'],'cases':rows}
    if args.packed:result['stageSHA256']=hashlib.sha256(next(args.packed.parents[3].glob('*.gil')).read_bytes()).hexdigest()
    (args.out/'results.json').write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
    print(len(rows),sum(r['ticks'] for r in rows.values()),sum(len(r['failedTicks']) for r in rows.values()))
    assert args.original or not any(row['failedTicks'] for row in rows.values())
if __name__=='__main__':main()
