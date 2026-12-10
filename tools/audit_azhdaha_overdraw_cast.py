"""Exercise a precompiled-pose foreground cache and native fallback over all WZ11 Cryo ticks."""
import argparse
import gzip
import json
from pathlib import Path
from collections import Counter

import numpy as np
from PIL import ImageColor
from audit_azhdaha_overdraw import optimize
from audit_native_azhdaha import FIXTURE
from audit_packed_roar import load_engine
from audit_weekly_foreground import SETUP, partition, rasterize
from runtime import ROOT, native


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();args.out.mkdir(exist_ok=True,parents=True)
    lua,ctx=load_engine(args.readback,args.readback)
    view=(args.readback/'MapleView.lua').read_text(encoding='utf8')
    view=view.split('local workshop,workshopIndex=nil,1')[0]
    a='local runs={}\nlocal previous={}\nlocal stride=width+1'
    assert view.count(a)==1
    view=view.replace(a,'ctx.rawCells=cells;if ctx.cellsOnly then return end\n'+a)
    lua.globals().Color=lua.eval('{FromRGBA=function() return 1 end, FromRGB=function() return 1 end}')
    painter=(ROOT/'tools/verify_azhdaha_native_painter.lua').read_text(encoding='utf8')
    lua.execute(view+painter+'ctx.bindState=function(v)s=v end;ctx.raster=raster;ctx.fit=fitForeground\nend')(ctx)
    lua.eval(SETUP)(ctx)
    spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
    def compile_base(runs,reference):
        grid,colors=rasterize(runs,192)
        opaque=np.array([False]+[ImageColor.getcolor(c,'RGBA')[3]==255 for c in colors[1:]])
        grid=np.where(opaque[grid],grid,0)
        if reference is not None:
            observed,observed_colors=rasterize(reference,192)
            allowed=np.array([False]+[ImageColor.getcolor(c,'RGBA')[3]==255 for c in observed_colors[1:]])
            grid=np.where((grid!=0)&allowed[observed],observed,0)
            colors=observed_colors
        parts=partition(grid)
        orders=[sorted(parts,key=lambda c:-len(parts[c])),sorted(parts,key=lambda c:-(grid==c).sum())]
        best=min((optimize(grid,colors,order)[0] for order in orders),key=len)
        world=[[x*5,y*5,w*5,h*5,colors[c]] for x,y,w,h,c in best]
        return lua.table_from(world,recursive=True)
    ctx.compileBase=compile_base
    module=lua.execute((ROOT/'tools/azhdaha_overdraw_cast.lua').read_bytes())(ctx)
    fixture=lua.eval(FIXTURE)
    run=lua.execute((ROOT/'tools/verify_azhdaha_overdraw_cast.lua').read_bytes())
    train,_,bank,_,_,_=module
    for side in (-1,1):
        s,w,cast,*_=fixture(ctx,spec,'WZ11.cryo',side)
        for tick in range(408):
            if tick:ctx.C.step(s,1/60,lua.table())
            f=ctx.C.frame(s,'sprite','h64c32')
            train(s,f,False)
            train(s,f,True)
    # Use a fresh module containing only shipped pose data during all four replays.
    _,candidate,cache,identify,install,_=lua.execute((ROOT/'tools/azhdaha_overdraw_cast.lua').read_bytes())(ctx)
    for key,entry in bank.items():install(key,entry.runs)
    keys={key:native(entry.runs) for key,entry in cache.items()}
    with gzip.GzipFile(args.out/'pose-rectangles.json.gz',mode='wb',mtime=0) as gz:
        gz.write(json.dumps(keys,separators=(',',':'),sort_keys=True).encode())

    all_runs={}
    for side in (-1,1):
        for walk in (False,True):
            s,w,cast,*_=fixture(ctx,spec,'WZ11.cryo',side)
            values=run(ctx,s,w,cast,identify,candidate,side,walk)
            rows=native(values)
            all_runs[f'{side}/{walk}']=rows
            print(side,walk,Counter(v['decision'] for v in rows),flush=True)
    with gzip.GzipFile(args.out/'frames.json.gz',mode='wb',mtime=0) as gz:
        gz.write(json.dumps(all_runs,separators=(',',':'),sort_keys=True).encode())
    for name,rows in all_runs.items():
        assert len(rows)==408
    # Half-open intervals drawn with 0.25 extra UI units must hit the same
    # pixel centres on both axes as the source grid, for any ordered rectangle.
    bounds={}
    for screen_w,screen_h in ((960,540),(1280,720),(1600,900),(1920,1080),(1366,768)):
        def axis(n,k):
            edge=np.arange(k+1)*n/k
            return bool(np.array_equal(np.ceil(edge-.5),np.ceil(edge-.125-.5))
                        and np.array_equal(np.ceil(edge-.5),np.ceil(edge+.125-.5)))
        bounds[f'{screen_w}x{screen_h}']=axis(screen_w,192) and axis(screen_h,108)
    assert list(bounds.values())==[True,True,True,True,False]
    import hashlib
    summary={'viewportEdgeEquality':bounds,'poses':len(keys),'paths':{}}
    for label,rows in all_runs.items():
        def stats(field):
            vals=np.array([r[field] for r in rows])
            return dict(median=round(float(np.median(vals)),3),p95=round(float(np.quantile(vals,.95)),3),
                        maximum=round(float(vals.max()),3),sum=round(float(vals.sum()),3))
        d=summary['paths'][label]=dict(frames=len(rows),routes=dict(Counter(r['decision'] for r in rows)),
              widths=dict(Counter(r['selectedWidth'] for r in rows)),
              poses=dict(Counter(r['pose'] for r in rows)),
              foreground=stats('selectedCount'),nativeWrites=stats('baselineWrites'),
              candidateWrites=stats('selectedWrites'),nativeFitMs=stats('baselineMs'),
              candidatePreparationMs=stats('candidateMs'))
        d['sameResolutionPixelsChecked']=sum(192*108 for r in rows if r['selectedWidth']==192)
        d['baseStateSha256']=hashlib.sha256(json.dumps([(r['tick'],r['hp'],r['x'],r['y'],r['phase'])
                    for r in rows],separators=(',',':')).encode()).hexdigest()
    (args.out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n',encoding='utf8')
    print('poses',len(keys))


if __name__=='__main__':
    main()
