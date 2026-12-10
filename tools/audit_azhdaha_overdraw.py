"""Lossless ordered five-tuple coverage of R474's WZ11 Cryo frame on the fitting ladder."""
import argparse
import gzip
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from numba import njit
from PIL import Image, ImageColor, ImageDraw
from audit_native_azhdaha import FIXTURE
from audit_packed_roar import load_engine
from audit_weekly_foreground import SETUP, rasterize, partition


@njit(cache=True)
def candidates(allowed, wanted):
    # Every maximal all-allowed rectangle ends at a histogram bar and cannot
    # extend to the next row. Keep only rectangles spanning multiple targets.
    h,w=allowed.shape
    sums=np.zeros((h+1,w+1),np.int32)
    blocked=np.zeros((h,w+1),np.int32)
    for y in range(h):
        n=0
        for x in range(w):
            n+=wanted[y,x]
            sums[y+1,x+1]=sums[y,x+1]+n
            blocked[y,x+1]=blocked[y,x]+(not allowed[y,x])
    heights=np.zeros(w+1,np.int32)
    stack=np.zeros((w+1,2),np.int32)
    boxes=np.empty((w*h,5),np.int32)
    count=0
    for y in range(h):
        for x in range(w):
            heights[x]=heights[x]+1 if allowed[y,x] else 0
        n=0
        for x in range(w+1):
            start=x
            while n and stack[n-1,1]>heights[x]:
                n-=1
                start,bh=stack[n]
                top=y+1-bh
                if y+1<h and blocked[y+1,x]==blocked[y+1,start]:continue
                score=sums[y+1,x]-sums[top,x]-sums[y+1,start]+sums[top,start]
                if score>1:
                    boxes[count]=[start,top,x,y+1,score]
                    count+=1
            if heights[x] and (not n or stack[n-1,1]<heights[x]):
                stack[n]=[start,heights[x]]
                n+=1
    return boxes[:count]


@njit(cache=True)
def greedy(wanted,boxes,order):
    remaining=wanted.copy()
    out=np.zeros((wanted.sum(),4),np.int32)
    count=0
    accepted=np.zeros(len(boxes),np.bool_)
    for threshold in (256,64,16,4,2):
        for i in order:
            if accepted[i] or boxes[i,4]<threshold:continue
            x,y,r,b,_=boxes[i]
            budget=0
            xmax,ymax,xmin,ymin=x,y,r,b
            for v in range(y,b):
                for u in range(x,r):
                    if remaining[v,u]:
                        budget+=1
                        xmin=min(xmin,u);xmax=max(xmax,u)
                        ymin=min(ymin,v);ymax=max(ymax,v)
            if budget<threshold:continue
            accepted[i]=True
            remaining[ymin:ymax+1,xmin:xmax+1]=False
            out[count]=[xmin,ymin,xmax-xmin+1,ymax-ymin+1]
            count+=1
    for y in range(wanted.shape[0]):
        for x in range(wanted.shape[1]):
            if remaining[y,x]:
                out[count]=[x,y,1,1]
                count+=1
    return out[:count]


def optimize(grid,colors,order):
    alpha=np.array([0]+[ImageColor.getcolor(c,'RGBA')[3] for c in colors[1:]])
    # Opaque draws can later be covered only by another opaque color. A
    # translucent pixel must blend against the original, unknown background.
    future=alpha[grid]==255
    result=[]
    for c in order:
        target=grid==c
        if alpha[c]!=255:
            hh=partition(target);vv=partition(target,True)
            spans=np.array(min((hh[1],vv[1]),key=len),dtype=int)[:,:4].tolist()
        else:
            boxes=candidates(future,target)
            rank=np.argsort(-boxes[:,4],kind='stable')
            spans=greedy(target,boxes,rank).tolist()
            future[target]=False
        result.extend([*rect,c] for rect in spans)
    recon=np.zeros_like(grid)
    painted=np.zeros_like(grid,dtype=np.uint16)
    for x,y,w,h,c in result:
        recon[y:y+h,x:x+w]=c
        painted[y:y+h,x:x+w]+=1
    assert np.array_equal(recon,grid)
    assert np.all(painted[alpha[grid]==0]==0) and np.all(painted[(alpha[grid]>0)&(alpha[grid]<255)]==1)
    return result,int(painted.max()),int(painted.sum())


def projection_test(runs,boxes,width,colors,out,emit,repair):
    # Pixel-center model of applyRun's +0.25-size adjustment, drawing in tuple
    # order over transparent RGBA. This is not a GPU/antialiasing benchmark.
    from math import ceil
    baseline=[[r[i] for i in range(1,6)] for r in runs.values()]
    result={}
    shade={c:ImageColor.getcolor(c,'RGBA') for c in colors[1:]}
    def render(rows,pixels,pad):
        plane=Image.new('RGBA',(pixels,pixels*9//16))
        scale=pixels/960
        for x,y,w,h,c in rows:
            l,r,t,b=(ceil(v-.5) for v in (x*scale-pad/2,(x+w)*scale+pad/2,
                                            y*scale-pad/2,(y+h)*scale+pad/2))
            if r>l and b>t:
                if shade[c][3]==255:
                    plane.paste(shade[c],(l,t,r,b))
                else:
                    plane.alpha_composite(Image.new('RGBA',(r-l,b-t),shade[c]),(l,t))
        return np.array(plane)
    for pixels in ((width,960,1280,1920) if (emit or width==192) else (960,)):
        result[pixels]={}
        for pad in (0,.25):
            ref=render(baseline,pixels,pad)
            candidate=render(boxes,pixels,pad)
            mask=(ref!=candidate).any(axis=2)
            result[pixels][str(pad)]=int(mask.sum())
            if pixels==width: assert not mask.any()
            if pad and repair and mask.any() and (pixels==960 or emit):
                # Compile a device-specific reference on the physical sample
                # grid. Here each control edge lies between pixel centers even
                # after applyRun expands it by a quarter of a control unit.
                packed=np.ascontiguousarray(ref).view(np.uint32).reshape(ref.shape[:2])
                values,inverse=np.unique(packed,return_inverse=True)
                assert values[0]==0
                ids=inverse.reshape(ref.shape[:2])
                palette=['transparent']+['#'+np.uint32(value).tobytes().hex() for value in values[1:]]
                hspan=partition(ids)
                order=sorted(hspan,key=lambda c:-len(hspan[c]))
                start=perf_counter()
                freq=np.bincount(ids.ravel())
                choices=[order,sorted(hspan,key=lambda c:-freq[c]),
                         sorted(hspan,key=lambda c:-len(hspan[c])/(freq[c]**.5))]
                measures=[optimize(ids,palette,r) for r in choices]
                rebuilt,depth,painted=min(measures,key=lambda m:len(m[0]))
                elapsed=perf_counter()-start
                device=[[x*960/pixels,y*960/pixels,w*960/pixels,h*960/pixels,palette[c]]
                        for x,y,w,h,c in rebuilt]
                shade.update({c:ImageColor.getcolor(c,'RGBA') for c in palette[1:]})
                verify=render(device,pixels,.25)
                assert np.array_equal(verify,ref)
                result[pixels]['viewportSpecific']=dict(boxes=len(rebuilt),changedPixels=0,
                    maxLayers=depth,paintedPixels=painted,elapsedSeconds=round(elapsed,3))
                if len(rebuilt)<=5504:
                    with gzip.GzipFile(out/f'viewport-{width}-{pixels}.json.gz',mode='wb',mtime=0) as gz:
                        gz.write(json.dumps(device,separators=(',',':')).encode())
            if pixels==960 and pad and emit:
                image=Image.new('RGB',(960,540),(35,37,48))
                comp=Image.fromarray(candidate)
                image.paste(comp,mask=comp.getchannel('A'))
                image.paste((255,50,75),(0,0,960,540),Image.fromarray(mask))
                image.save(out/'projection-diff.png')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    lua,ctx=load_engine(args.readback,args.readback)
    view=(args.readback/'MapleView.lua').read_text(encoding='utf8')
    marker='local workshop,workshopIndex=nil,1'
    assert view.count(marker)==1
    lua.execute(view.split(marker)[0]+'ctx.bindState=function(v)s=v end;ctx.raster=raster\nend')(ctx)
    lua.eval(SETUP)(ctx)
    spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
    s,_,*_=lua.eval(FIXTURE)(ctx,spec,'WZ11.cryo',1)
    f,_=ctx.snapshot(s)
    def rgba_palette(colors):
        return np.array([(0,0,0,0)]+[ImageColor.getcolor(c,'RGBA') for c in colors[1:]],dtype=np.uint8)
    def grid_for(commands,width,terrain):
        runs=ctx.select(s,f,lua.table_from(commands),terrain,width)
        return rasterize(runs,width)
    report={}
    crops={}
    chosen=0
    for width in range(640,159,-16):
        runs=ctx.raster(f,width,width*9//16)
        grid,colors=rasterize(runs,width)
        if width in (176,192,208,640):
            pic=Image.fromarray(rgba_palette(colors)[grid])
            crops[width]=pic.resize((960,540),Image.Resampling.NEAREST).crop((310,120,626,336))
        freq=np.bincount(grid.ravel())
        horizontal=partition(grid)
        orders={'most-pixels':sorted(horizontal,key=lambda c:-freq[c]),
                'most-spans':sorted(horizontal,key=lambda c:-len(horizontal[c]))}
        best=None;stats={}
        for name,order in orders.items():
            start=perf_counter()
            boxes,depth,work=optimize(grid,colors,order)
            stats[name]=dict(boxes=len(boxes),maxLayers=depth,paintedPixels=work,elapsedSeconds=round(perf_counter()-start,3))
            if best is None or len(boxes)<len(best):best=boxes
        report[width]=dict(original=len(runs),options=stats,candidate=len(best),rgbaErrors=0)
        print(width,len(runs),len(best),flush=True)
        if width in (176,192,208,224,240,640):
            # Keep the native fixed layers in their original rasterized colours.
            # Cull body pixels hidden by warning/UI before layering, so the
            # native translucent warning still blends with the stage background.
            fixed_ids=list(range(2,len(f.draws)+1))
            tiles=[grid_for([],width,True),grid_for([1],width,False),grid_for(fixed_ids,width,False)]
            all_colors=list(colors)
            for _,local_colors in tiles:
                for c in local_colors:
                    if c not in all_colors:all_colors.append(c)
            floor,body,top=(np.array([all_colors.index(c) for c in pal])[plane] for plane,pal in tiles)
            # Underlays must be absent wherever the native final color is translucent.
            alpha=rgba_palette(colors)[:,3]
            # Native tint blending can yield an opaque shade over the body.
            top=np.where(top!=0,grid,0)
            floor=np.where(alpha[grid]==255,floor,0)
            body=np.where(alpha[grid]==255,body,0)
            body_h=partition(body)
            body_order=sorted(body_h,key=lambda c:-len(body_h[c]))
            body_boxes,_,_=optimize(body,all_colors,body_order)
            fixed_runs=sum(len(v) for plane in (floor,top) for v in partition(plane).values())
            recon=floor.copy()
            for x,y,w,h,c in body_boxes:recon[y:y+h,x:x+w]=c
            assert np.all(recon[(top!=0)&(rgba_palette(all_colors)[:,3][top]<255)]==0)
            recon=np.where(top!=0,top,recon)
            assert np.array_equal(recon,grid)
            # Alternative: remove every occluded body pixel before fitting. The
            # already-composited fixed pixels keep their exact native colours.
            visible=(top==0)&(body!=0)
            mask_body=np.where(visible,grid,0)
            mask_fixed=np.where(visible,0,grid)
            f_h,f_v=partition(mask_fixed),partition(mask_fixed,True)
            f_count=sum(min(len(rr),len(f_v[c])) for c,rr in f_h.items())
            b_h=partition(mask_body)
            orders_body=[sorted(b_h,key=lambda c:-len(b_h[c])),
                         sorted(b_h,key=lambda c:-(mask_body==c).sum())]
            packed=min((optimize(mask_body,colors,r)[0] for r in orders_body),key=len)
            rec=mask_fixed.copy()
            for x,y,w,h,c in packed:
                assert visible[y:y+h,x:x+w].all()
                rec[y:y+h,x:x+w]=c
            assert np.array_equal(rec,grid)
            report[width]['fixedLayers']=dict(fixed=fixed_runs,body=len(body_boxes),
                total=fixed_runs+len(body_boxes),rgbaErrors=0,
                visibleBodyOnly=dict(fixed=f_count,body=len(packed),total=f_count+len(packed)))
            if width==192:
                fixed_boxes=[box for c in f_h for box in min((f_h[c],f_v[c]),key=len)]
                world_fixed=[[x*960/width,y*960/width,w*960/width,h*960/width,colors[c]]
                             for x,y,w,h,c in fixed_boxes+packed]
                fixed_projections=projection_test(runs,world_fixed,width,colors,out,False,False)
                assert all(sample['0.25']==0 for sample in fixed_projections.values())
                report[width]['fixedLayers']['visibleBodyOnly']['projection']=fixed_projections
                with gzip.GzipFile(out/'fixed-192.json.gz',mode='wb',mtime=0) as gz:
                    gz.write(json.dumps(world_fixed,separators=(',',':')).encode())
        if not chosen and len(best)<=5504:
            chosen=width
            # Store five-tuples in the same 960x540 world coordinate system as raster().
            world=[[x*960/width,y*960/width,w*960/width,h*960/width,colors[c]] for x,y,w,h,c in best]
            with gzip.GzipFile(out/'ordered-runs.json.gz',mode='wb',mtime=0) as gz:
                gz.write(json.dumps(world,separators=(',',':')).encode())
            rgba=rgba_palette(colors)
            reference=rgba[grid]
            Image.fromarray(reference).save(out/'achieved.png')
            saved=json.loads(gzip.decompress((out/'ordered-runs.json.gz').read_bytes()))
            lookup={c:i for i,c in enumerate(colors)}
            decoded=np.zeros_like(grid)
            for x,y,w,h,c in saved:
                l,r,t,b=[round(v*width/960) for v in (x,x+w,y,y+h)]
                decoded[t:b,l:r]=lookup[c]
            assert np.array_equal(rgba[decoded],reference)
            report[width]['projection']=projection_test(runs,saved,width,colors,out,True,True)
        elif width in (176,192,224):
            world=[[x*960/width,y*960/width,w*960/width,h*960/width,colors[c]] for x,y,w,h,c in best]
            report[width]['projection']=projection_test(runs,world,width,colors,out,False,True)
            if width==192 and len(world)<=5504:
                with gzip.GzipFile(out/'portable-192.json.gz',mode='wb',mtime=0) as gz:
                    gz.write(json.dumps(world,separators=(',',':')).encode())

        if width<=176:break
    sheet=Image.new('RGB',(640,504),(27,33,45))
    for i,(w,label) in enumerate(((176,'Current'),(192,'Candidate'),(208,'Candidate'),(640,'Reference'))):
        x,y=i%2*320,i//2*252
        sheet.paste(crops[w],(x,y+30),crops[w])
        ImageDraw.Draw(sheet).text((x+8,y+8),f'{label} / {w}',fill='white')
    sheet.save(out/'head-detail.png')
    (out/'results.json').write_text(json.dumps(dict(mappedFrom='R474 WZ11.cryo tick 0',highestWidth=chosen,widths=report),indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
