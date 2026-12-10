"""Rerir hostile contact against actual submitted area and projectile draws, at 60 Hz."""
import argparse
import json
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from audit_boss_geometry import ROOT, rectangles, read
from audit_packed_roar import load_engine
from runtime import runtime


@lru_cache(maxsize=1024)
def measure(shapes, draws):
    all_x, all_y = [], []
    for kind, *p in shapes:
        if kind == "c":
            x,y,nx,ny,r = p[:5]
            all_x.extend([min(x,nx)-r,max(x,nx)+r])
            all_y.extend([min(y,ny)-r,max(y,ny)+r])
        else:
            x,y,nx,ny=p
            all_x.extend([x,nx]); all_y.extend([y,ny])
    corners=[]
    for x,y,w,h,*rotation in draws:
        angle=rotation[0] if rotation else 0
        co,si=np.cos(angle),np.sin(angle)
        xx=[x,x+w*co,x-h*si,x+w*co-h*si]
        yy=[y,y+w*si,y+h*co,y+w*si+h*co]
        all_x.extend(xx); all_y.extend(yy)
        corners.append((x,y,w,h,co,si))
    if not all_x:
        return (0,0,0,0), None
    l=max(0,int(np.floor(min(all_x)))-1); t=max(0,int(np.floor(min(all_y)))-1)
    r=min(960,int(np.ceil(max(all_x)))+1); b=min(540,int(np.ceil(max(all_y)))+1)
    if l>=r or t>=b:
        return (0,0,0,0),None
    yy,xx=np.ogrid[t+.5:b+.5,l+.5:r+.5]
    hits=np.zeros((b-t,r-l),bool); ink=hits.copy()
    for kind,*p in shapes:
        if kind=="r":
            x,y,nx,ny=p
            hits |= (xx>=x)&(xx<nx)&(yy>=y)&(yy<ny)
        else:
            x,y,nx,ny,rad,*clip=p
            dx,dy=nx-x,ny-y
            u=np.clip(((xx-x)*dx+(yy-y)*dy)/(dx*dx+dy*dy or 1),0,1)
            mask=(xx-x-u*dx)**2+(yy-y-u*dy)**2<=rad*rad
            if clip:
                x0,y0,x1,y1=clip
                mask &= (xx>=x0)&(xx<=x1)&(yy>=y0)&(yy<=y1)
            hits |= mask
    for x,y,w,h,co,si in corners:
        u,v=(xx-x)*co+(yy-y)*si,-(xx-x)*si+(yy-y)*co
        ink |= (u>=0)&(u<w)&(v>=0)&(v<h)
    def distance(a,b):
        diff=a&~b
        return int(diff.sum()),round(float(distance_transform_edt(~b)[diff].max()),3) if diff.any() and b.any() else 0
    result=(*distance(hits,ink),*distance(ink,hits))
    return result, (l,t, hits, ink)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path);p.add_argument("--packed",type=Path)
    args=p.parse_args(); args.out.mkdir(parents=True,exist_ok=True)
    if args.packed:
        lua,ctx=load_engine(args.packed,args.packed)
        core=ctx.C; spec=ctx.refs[601].rerir
        def module(name): return ctx.modules[name]()
    else:
        lua,core=runtime()
        data=read("stygian-matches.json")["matches"]["rerir"]
        cards=json.loads((ROOT/"docs/stygian-motion-v1/MANIFEST.json").read_text(encoding="utf8"))
        data["cards"]={c["id"]:c|{"variants":{v["name"]:v for v in c.get("variants",[])}} for c in cards["entries"] if c["boss"]=="rerir"}
        spec=lua.table_from(data,recursive=True)
        def module(name): return lua.execute((ROOT/(name+".lua")).read_bytes())
    probe=lua.execute((ROOT/"tools/audit_rerir_hazards.lua").read_bytes())
    results={}
    for key in sorted(spec.cards):
        for variant in [None,*spec.cards[key].variants]:
            for side in [-1,1]:
                name=key+("-"+variant if variant else "")+("-L" if side<0 else "-R")
                replay=probe(core,module("stygian-geometry"),module("stygian-rerir-moves"),module("stygian-rerir-view"),spec,key,variant,side)
                rows=[]; first=None;worst=-1;final=[];tick=0
                while True:
                    hit,ink,cue,burst,end=replay(tick)
                    if cue and first is None:first=tick
                    if burst:final.append(tick)
                    h,d=rectangles(hit),rectangles(ink)
                    if h or d:
                        metrics,raw=measure(h,d);rows.append([tick,*metrics,bool(h),bool(d)])
                        if raw and sum(metrics[::2])>worst:
                            worst=sum(metrics[::2]);l,t,a,b=raw
                            overlay=np.zeros((*a.shape,3),dtype=np.uint8)
                            overlay[a]=[245,75,75];overlay[b]=[76,140,255];overlay[a&b]=[170,250,170]
                            Image.fromarray(overlay).save(args.out/(name+".png"))
                    tick+=1
                    if tick>=end:break
                results[name]={"ticks":tick,"firstCue":first,"conditionalFinalDisplay":final,"frames":rows}
    (args.out/"geometry.json").write_text(json.dumps(results,separators=(",",":"))+"\n",encoding="utf8")
    print(len(results),sum(r["ticks"] for r in results.values()))


if __name__=="__main__":
    main()
