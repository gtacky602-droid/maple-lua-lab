"""Render the on-disk pose bank through the R474 Lua candidate at selected times."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from PIL import Image,ImageColor,ImageDraw

from audit_azhdaha_overdraw_cast import FIXTURE,ROOT,SETUP,load_engine,rasterize
from runtime import native


def picture(runs,width):
    pixels,colors=rasterize(runs,width)
    lut=np.array([(0,0,0,0)]+[ImageColor.getcolor(c,'RGBA') for c in colors[1:]],dtype=np.uint8)
    return Image.fromarray(lut[pixels])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args()
    logs=json.loads(gzip.decompress((args.out/'frames.json.gz').read_bytes()))
    all_poses=json.loads(gzip.decompress((args.out/'pose-rectangles.json.gz').read_bytes()))
    retained={row['pose'] for rows in logs.values() for row in rows}
    retained.update(f"{r['pose']}:{r['tick']//48}" for rows in logs.values() for r in rows if r['decision']=='phase')
    selected={k:all_poses[k] for k in sorted(retained)}
    data=json.dumps(selected,separators=(',',':')).encode()
    with gzip.GzipFile(args.out/'active-poses.json.gz',mode='wb',mtime=0) as gz:gz.write(data)
    # Read the serialized candidate, so an in-memory object cannot mask export errors.
    bank=json.loads(gzip.decompress((args.out/'active-poses.json.gz').read_bytes()))
    lua,ctx=load_engine(args.readback,args.readback)
    view=(args.readback/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    anchor='local runs={}\nlocal previous={}\nlocal stride=width+1'
    assert view.count(anchor)==1
    view=view.replace(anchor,'ctx.rawCells=cells;if ctx.cellsOnly then return end\n'+anchor)
    lua.execute(view+'ctx.bindState=function(v)s=v end;ctx.raster=raster;ctx.fit=fitForeground\nend')(ctx)
    lua.eval(SETUP)(ctx)
    _,candidate,_,_,install,select_best=lua.execute((ROOT/'tools/azhdaha_overdraw_cast.lua').read_bytes())(ctx)
    from time import perf_counter
    measure=lua.eval('function() collectgarbage("collect"); return collectgarbage("count") end')
    before_kib=measure()
    started=perf_counter()
    for key,rects in bank.items():install(key,lua.table_from(rects,recursive=True))
    load_ms=(perf_counter()-started)*1000
    bank_kib=measure()-before_kib
    # Reuse the 192-wide sample when the native fitter has it, or make a single
    # extra probe just before it would drop below 192. Wider native fits win.
    source=view[view.index('local lastWidth,lastBudget,probeIn=640,0,0'):]
    marker='width=nextWidth\nend\nend'
    assert source.count(marker)==1
    source=source.replace(marker,"""if width>=192 and nextWidth<192 then
 local boxes,reason=candidate(f,viewW,viewH,limit,width==192 and ctx.rawCells or nil)
 if boxes then lastWidth=192;if #boxes<limit*.72 then probeIn=0 end;return boxes,192,reason end
end
"""+marker)
    fit=lua.execute('return function(ctx,candidate,viewW,viewH) local raster=ctx.raster;'
                    +source+';return fitForeground end')(ctx,candidate,1600,900)

    spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
    fixture=lua.eval(FIXTURE)
    sheet=Image.new('RGB',(960,644),(26,33,46));pen=ImageDraw.Draw(sheet)
    samples=[]
    for i,(key,route) in enumerate(logs.items()):
        side_s,walk_s=key.split('/')
        side,walk=int(side_s),walk_s=='True'
        candidates=[r for r in route if r['decision']=='phase']
        targets=sorted({0, candidates[len(candidates)//2]['tick'] if candidates else 200,407})
        s,w,cast,*_=fixture(ctx,spec,'WZ11.cryo',side)
        for t in range(408):
            if t:ctx.C.step(s,1/60,lua.table_from({'left':walk and side<0 and t>54,'right':walk and side>0 and t>54}))
            if t not in targets:continue
            frame=ctx.C.frame(s,'sprite','h64c32')
            start=perf_counter()
            base,width=ctx.fit(frame,5504)
            original_ms=(perf_counter()-start)*1000
            values=candidate(frame,1600,900,5504);chosen,route_name=values[:2]
            assert route_name==route[t]['decision']
            assert candidate(frame,1600,900,5504,lua.table())[1]=='alpha'
            selected_boxes,selected_width,selected_reason=select_best(frame,1600,900,5504,base,width)
            assert selected_reason==route_name
            same=lua.eval('rawequal')
            for vw,vh,limit,prior,expected in ((1366,768,5504,width,'viewport'),
                                               (960,540,1,width,'capacity'),
                                               (960,540,5504,320,'native-wide')):
                preserved,ret_width,why=select_best(frame,vw,vh,limit,base,prior)
                assert same(base,preserved) and ret_width==prior and why==expected
            start=perf_counter()
            fast_boxes,fast_width,fast_decision=fit(frame,5504)
            duration=(perf_counter()-start)*1000
            assert fast_width==selected_width and fast_decision==selected_reason
            assert len(fast_boxes)==len(selected_boxes)
            a=picture(fast_boxes,fast_width)
            b=picture(ctx.raster(frame,selected_width,selected_width*9//16),selected_width)
            assert a.tobytes()==b.tobytes()
            x=targets.index(t)*320;y=i*161
            pic=a.resize((288,162),Image.Resampling.NEAREST).crop((0,19,288,155))
            sheet.paste(pic,(x+8,y+22),pic)
            pen.text((x+8,y+4),f"{'L' if side<0 else 'R'} {'walk' if walk else 'still'} t{t} / {route_name} / {len(selected_boxes)}",fill='white')
            samples.append(dict(path=key,tick=t,decision=route_name,width=selected_width,slots=len(selected_boxes),rgbaErrors=0,nativeFitMs=round(original_ms,3),integratedFitMs=round(duration,3)))
        # Unseen body positions and unsupported canvas dimensions use normal rendering.
        f=ctx.C.frame(s,'sprite','h64c32')
        for d in f.draws.values():
            if d.source=='azhdaha-idle-source-v1.png':d.x+=.25
        assert candidate(f,1600,900,5504)[1]=='pose'
        assert candidate(f,1366,768,5504)[1]=='viewport'
    sheet.save(args.out/'sampled-poses.png')
    with (args.out/'sampled-poses.json').open('w',encoding='utf8') as stream:
        json.dump(dict(samples=samples,retained=len(bank),original=len(all_poses),
                       uncompressedBytes=len(data),gzipBytes=(args.out/'active-poses.json.gz').stat().st_size,
                       rectangles=sum(map(len,bank.values())),bankLuaKiB=round(bank_kib,2),
                       loadMs=round(load_ms,3)),stream,indent=2)
        stream.write('\n')


if __name__=='__main__':
    main()
