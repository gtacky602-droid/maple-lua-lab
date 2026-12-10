"""Restore only canonical runs that own an incorrect protected pixel in a native projection."""
import argparse,base64,hashlib,json,zlib
from pathlib import Path
import numpy as np
from audit_boss_raster import profiles,runs,render
from audit_chapter_h48_budget import PROFILE,pixels,protected,encode
from audit_chapter_h48_zoom import isolated,native_grid,delta,board
from measure_canopy_native_cleanup import startup,to_image
from rect_decompose import optimize as rect_opt
from audit_azhdaha_overdraw import optimize as covers
from audit_weekly_foreground import partition

def generate(entry,ctx,lua,art,pose,transforms):
    raw=profiles(entry)[PROFILE];r=runs(raw)
    grid=lambda rows:dict(width=raw['width'],height=raw['height'],runs=rows)
    original=render(raw,r)
    obj=grid(r)
    remote=art.profiles[PROFILE]
    cases=[(s,f,w) for s in (1.,1.5) for f in (False,True) for w in (624,640)]
    for key in transforms:
        name,x,y,h,flip=key.split('/')
        if name==pose:cases.append((1,flip=='true',640,float(x),float(y),float(h)))
    def capture(g,case):
        if len(case)==3:return np.array(isolated(ctx,lua,art,g,'canopy',*case))
        _,flip,width,x,y,h=case
        art.profiles[PROFILE]=g
        f=lua.table(draws=lua.table())
        ctx.C.drawFieldDisplayArt(f,art,x,y,h,'rect',PROFILE,flip,None,None,None,159)
        image=to_image(ctx.raster(f,width,width*9//16),width)
        return np.array(image.crop((int(x-125),int(y-h-30),int(x+125),int(y+12))))
    def project(g):
        live=native_grid(g,lua)
        return [capture(live,case) for case in cases]
    # Use the shipped grid, including its nearest-rounding behaviour, for colour gates.
    refs=[capture(remote,case) for case in cases]
    lock=protected('canopy',pose,original[:,:,3]>0)
    locks=[a[:,:,3]>0 for a in project(encode(lock.astype(np.uint8),np.uint8([[255,0,255]])))]
    markers=project(grid([[*v[:4],f'#{i+65536:06x}'] for i,v in enumerate(r)]))
    owners=[a[:,:,0].astype(int)*65536+a[:,:,1].astype(int)*256+a[:,:,2].astype(int)-65536 for a in markers]
    palette=['transparent']+sorted({q[4] for q in r});idx=np.zeros(lock.shape,int)
    for x,y,w,h,c in r:idx[y:y+h,x:x+w]=palette.index(c)
    trials={'packed':rect_opt(obj)[0]['runs']}
    parts=partition(idx)
    for k,order in [('area',sorted(parts,key=lambda c:-(idx==c).sum())),
                    ('spans',sorted(parts,key=lambda c:-len(parts[c])))]:
        boxes,_,_=covers(idx,palette,order)
        trials[k]=[[x,y,w,h,palette[c]] for x,y,w,h,c in boxes]
    best=None;report=[]
    for name,seq in trials.items():
        keep=set()
        for it in range(12):
            rows=seq+[r[i] for i in sorted(keep)]
            screens=project(grid(rows))
            bad=[lk&(ref!=pic).any(axis=2) for lk,ref,pic in zip(locks,refs,screens)]
            miss=sum(int(v.sum()) for v in bad)
            if not miss: break
            additions={int(i) for a,m in zip(owners,bad) for i in np.unique(a[m]) if 0<=i<len(r)}-keep
            if not additions:break
            keep.update(additions)
        metrics=[dict(scale=q[0],flip=q[1],width=q[2],locked=int(m.sum()),realTransform=list(q[3:]),**delta(ref,pic))
                 for q,m,ref,pic in zip(cases,bad,refs,screens)]
        good=all(not m['locked'] and m['median']<=3.5 and m['p95']<=9 and m['iou']>=.96 and m['groundPx']<=1 for m in metrics)
        assert np.array_equal(original,render(raw,rows))
        report.append(dict(method=name,rectangles=len(rows),repairs=len(keep),passVisual=good,views=metrics))
        if good and (not best or len(rows)<len(best[0])):best=rows,name,screens
    return best,report,refs

def main():
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('candidates',type=Path,nargs='+');p.add_argument('--out',type=Path,required=True);p.add_argument('--combat-poses',type=Path);a=p.parse_args()
    out=a.out;out.mkdir(exist_ok=True,parents=True)
    transforms=json.loads(a.combat_poses.read_bytes())['transforms'] if a.combat_poses else {}
    result={};receipt={};working=None;images=[]
    for n,path in enumerate(a.candidates):
        src=json.loads(path.read_bytes())
        ctx,lua,state=startup(a.gil);state.platforms=lua.table()
        if working is None:working=json.loads(path.read_bytes())
        for pose,entry in src['poses'].items():
            best,record,refs=generate(entry,ctx,lua,ctx.C.canopySheetArt[pose],pose,transforms)
            row=receipt.setdefault(pose,{'experiments':[]})
            row['experiments'].append(dict(candidate=n,methods=record))
            if best and (pose not in result or len(best[0])<result[pose]['totalRuns']):
                rects,name,screens=best;g=profiles(entry)[PROFILE];data=bytearray()
                for x,y,w,h,c in rects:data.extend([x,y,w-1,h-1,*bytes.fromhex(c[1:])])
                result[pose]=dict(width=g['width'],height=g['height'],data=base64.b64encode(zlib.compress(data,9,wbits=-15)).decode(),totalRuns=len(rects),
                        rgbaSHA256=hashlib.sha256(pixels(entry).tobytes()).hexdigest())
                row['selected']={'candidate':n,'method':name,'runs':len(rects)}
                working['poses'][pose]=entry
                images=[i for i in images if i[0]!=pose];from PIL import Image
                images.append((pose,Image.fromarray(refs[6]),Image.fromarray(screens[6])))
            print(n,pose,row.get('selected'),flush=True)
    assert len(result)==6
    for name,payload in [('layers',result),('canopy-h48',working),('audit',receipt)]:
        (out/(name+'.json')).write_text(json.dumps(payload,separators=(',',':'))+'\n',encoding='utf8')
    board(images,out/'comparison.png','region + repaired layers')

if __name__=='__main__':main()
