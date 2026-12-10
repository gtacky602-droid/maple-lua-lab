"""Audit the submitted Wanderer attack fill and cue extents at 960x540, 60 Hz."""
import argparse
import json
from pathlib import Path
import subprocess
import hashlib
from audit_boss_geometry import ROOT,compare,overlay,read,rectangles
from audit_packed_roar import load_engine
from runtime import runtime

def measure(replay,out,slug):
    periods=[];warning=[];failed=[];warning_errors=[];first_worst=None;worst=-1;frames=[];markers={}
    t=0
    while True:
        hit,draw,outline,end,marks,drop,recover=replay(t)
        hit,draw=rectangles(hit),rectangles(draw)
        if marks:markers.setdefault(marks,t)
        groups=list(outline.values())
        for group in groups:
            ink=rectangles(group.part)
            l=min(r[0] for r in ink);r=max(r[0]+r[2] for r in ink)
            top=min(r[1] for r in ink);b=max(r[1]+r[3] for r in ink)
            expected=tuple(group.shape.values())
            extent=(l,top,r-l,b-top)
            if extent!=expected:
                error=compare((expected,),(extent,))
                if error['invisible_area_px'] or error['visual_only_area_px']:
                    warning_errors.append([t,error])
        if groups and not hit:
            if warning and warning[-1][1]==t-1:warning[-1][1]=t
            else:warning.append([t,t])
        if hit:
            if periods and periods[-1][1]==t-1:periods[-1][1]=t
            else:periods.append([t,t])
        if hit or draw:
            m=compare(hit,draw)
            area=m['invisible_area_px']+m['visual_only_area_px']
            if area or bool(hit)!=bool(draw):failed.append(t)
            frames.append([t,m['invisible_area_px'],m['visual_only_area_px'],m['invisible_max_distance_px'],m['visual_only_max_distance_px']])
            if area>worst:worst=area;first_worst=(hit,draw,t)
        if t+1>=end:break
        t+=1
    if first_worst:
        h,d,at=first_worst;overlay(out/(slug+'.png'),h,d)
    return {'ticks':t+1,'warningExtentErrors':warning_errors,'warnings':warning,'hits':periods,'markCollectedAt':markers,'forcedLanding':drop,'recover':recover,'failedTicks':failed,'activeFrames':frames,'overlay':slug+'.png' if first_worst else None}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('out',type=Path);parser.add_argument('--original',action='store_true');parser.add_argument('--packed',type=Path);parser.add_argument('--overlay',type=Path);args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    if args.packed:
        lua,ctx=load_engine(args.packed,args.overlay or args.packed);core=ctx.C
        def module(k):return ctx.modules[k]()
        spec=ctx.refs[601].wanderer
        assert spec.moves.WD06
    else:
        lua,core=runtime();spec=lua.table_from(read('stygian-matches.json')['matches']['wanderer'],recursive=True)
        def module(k):
            if args.original and k=='stygian-wanderer-view':
                return lua.execute(subprocess.check_output(['git','show','5716d8c1:stygian-wanderer-view.lua'],cwd=ROOT))
            return lua.execute((ROOT/(k+'.lua')).read_text(encoding='utf8'))
    probe=lua.execute((ROOT/'tools/audit_wanderer_hazards.lua').read_text(encoding='utf8'))
    rows={}
    for key in sorted(spec.moves):
        for direction in (-1,1):
            for success in ([False,True] if key in ('WD03','WD06') else [False]):
                name=key+('-L' if direction<0 else '-R')+('-marks' if success else '')
                replay=probe(core,module('stygian-geometry'),module('stygian-wanderer-moves'),module('stygian-wanderer-view'),spec,key,direction,success)
                row=measure(replay,args.out,name)
                expected=[[w[1],w[2]-1] for w in spec.moves[key].windows.values()]
                if key=='WD03' and success:
                    expected=[]
                    assert row['forcedLanding'] and row['recover']>row['forcedLanding']
                if success:
                    assert len(row['markCollectedAt'])==len(spec.moves[key].marks)
                assert row['hits']==expected,(name,row['hits'],expected)
                rows[name]=row
    data={'columns':['tick','invisiblePx','visualOnlyPx','invisibleDistance','visualOnlyDistance'],'stageSHA256':None,'cases':rows}
    if args.packed:data['stageSHA256']=hashlib.sha256(next(args.packed.parents[3].glob('*.gil')).read_bytes()).hexdigest()
    (args.out/'results.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    print(len(rows),sum(r['ticks'] for r in rows.values()),sum(len(r['failedTicks']) for r in rows.values()))
    assert args.original or not any(r['failedTicks'] or r['warningExtentErrors'] for r in rows.values())
if __name__=='__main__':main()
