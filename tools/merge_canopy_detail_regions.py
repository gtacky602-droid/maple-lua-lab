"""Merge small connected detail regions under budgets for both shipped and original colours."""
import argparse,copy,json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation,label,find_objects
from skimage.color import rgb2lab,deltaE_ciede2000
from audit_chapter_h48_budget import ASSETS,FILES,PROFILE,pixels,protected,encode
from audit_boss_raster import compare

def merge(name,start,original,shipped):
    a,b,c=map(pixels,(original,shipped,start))
    mask=b[:,:,3]>0
    lock=binary_dilation(protected('canopy',name,mask),iterations=2,structure=np.ones((3,3)))
    colors=np.unique(b[mask,:3],axis=0)
    def plane(pic):
        p=np.zeros(mask.shape,np.int16)
        for i,color in enumerate(colors,1):p[mask&np.all(pic[:,:,:3]==color,axis=2)]=i
        return p
    a,b,c=map(plane,(a,b,c))
    labs=rgb2lab(colors[None])[0]
    dist=deltaE_ciede2000(labs[:,None],labs[None,:])
    weight=np.bincount(np.asarray(Image.fromarray(np.arange(mask.size,dtype=np.int32).reshape(mask.shape)).resize(
        tuple(start['box'][2:]),Image.Resampling.NEAREST)).ravel(),minlength=mask.size).reshape(mask.shape)
    total=weight[mask].sum()
    gates=(3.49,8.99)
    rem=np.array([(p*total) for _ in (a,b) for p in (.49,.049)])
    for k,source in enumerate((a,b)):
        cur=dist[source-1,c-1]
        for j,threshold in enumerate(gates):rem[2*k+j]-=weight[mask&(cur>threshold)].sum()
    assert np.all(rem>=-total*.01)
    changed=0
    for maxarea in (2,5,12,30,65):
        ops=[]
        for i in np.unique(c[mask]):
            groups,num=label(c==i)
            for idx,sl in enumerate(find_objects(groups),1):
                block=groups[sl]==idx
                y,x=np.where(block);y+=sl[0].start;x+=sl[1].start
                if len(y)>maxarea or lock[y,x].any():continue
                around=[]
                for dy,dx in ((-1,0),(1,0),(0,1),(0,-1)):
                    ya=(y+dy).clip(0,mask.shape[0]-1);xa=(x+dx).clip(0,mask.shape[1]-1)
                    around.extend(c[ya,xa].tolist())
                hist=np.bincount(around,minlength=len(colors)+1)
                hist[0]=hist[i]=0
                for dest in np.flatnonzero(hist):
                    err=max(dist[a[y,x]-1,dest-1].max(),dist[b[y,x]-1,dest-1].max())
                    if err>24:continue
                    priority=hist[dest]/(1+dist[i-1,dest-1]*.18)
                    ops.append((-priority,i,dest,y,x))
        for _,i,dest,y,x in sorted(ops,key=lambda t:t[0]):
            if not np.all(c[y,x]==i):continue
            delta=[]
            for src in (a,b):
                old,new=dist[src[y,x]-1,i-1],dist[src[y,x]-1,dest-1]
                for threshold in gates:
                    delta.append(weight[y,x][new>threshold].sum()-weight[y,x][old>threshold].sum())
            delta=np.array(delta)
            if np.any((delta>0)&(delta>rem)):continue
            c[y,x]=dest;rem-=delta;changed+=len(y)
    cand=copy.deepcopy(start);cand['profile'][PROFILE]=encode(c,colors)
    metrics=[compare(q,cand,PROFILE)[0] for q in (original,shipped)]
    assert all(flag for m in metrics for k,flag in m['checks'].items() if k!='rectangles')
    return cand,dict(pixelEdits=changed,metrics=metrics)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('prior',type=Path);p.add_argument('out',type=Path);args=p.parse_args()
    data=json.loads(args.prior.read_bytes());original,shipped=[json.loads((ASSETS/k).read_bytes()) for k in FILES['canopy']]
    audit={}
    for name,source in data['poses'].items():
        data['poses'][name],audit[name]=merge(name,source,original['poses'][name],shipped['poses'][name])
        print(name,audit[name]['pixelEdits'],flush=True)
    args.out.mkdir(parents=True,exist_ok=True)
    for name,d in [('canopy-h48',data),('regions',audit)]:
        (args.out/(name+'.json')).write_text(json.dumps(d,separators=(',',':'))+'\n',encoding='utf8')
