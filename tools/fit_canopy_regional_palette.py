"""Consolidate local canopy texture colours under the existing two-reference gates."""
import argparse
import copy
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import binary_dilation,convolve
from skimage.color import rgb2lab,deltaE_ciede2000
from audit_boss_raster import profiles,runs,compare
from audit_chapter_h48_budget import ASSETS,FILES,PROFILE,pixels,protected,encode


def propose(entry,source,shipped,pose):
    start=pixels(entry);old=pixels(shipped);ref=pixels(source)
    mask=old[:,:,3]>0
    guard=binary_dilation(protected('canopy',pose,mask),iterations=2,structure=np.ones((3,3)))
    colors=np.unique(old[mask,:3],axis=0)
    def indices(a):
        result=np.zeros(mask.shape,np.int16)
        for i,c in enumerate(colors,1):result[mask&np.all(a[:,:,:3]==c,axis=2)]=i
        assert np.all(result[mask]>0)
        return result
    initial,base,orig=map(indices,[start,old,ref]);labs=rgb2lab(colors[None])[0]
    errors=deltaE_ciede2000(labs[:,None],labs[None,:])
    err=np.maximum(errors[base-1],errors[orig-1])
    # Preserve the source tail of outliers. Recolour within a reference's
    # current error band, or within the existing 3.5 / 9.0 median / P95 bounds.
    yy,xx=np.indices(mask.shape)
    existing=err[yy,xx,initial-1]
    best=copy.deepcopy(entry);best_n=float("inf");trials=[]
    for block in (8,16,32):
        hist=np.zeros((*mask.shape,len(colors)),dtype=np.float32)
        for y in range(0,len(initial),block):
            for x in range(0,initial.shape[1],block):
                counts=np.bincount(initial[y:y+block,x:x+block].ravel(),minlength=len(colors)+1)[1:]
                hist[y:y+block,x:x+block]=np.log1p(counts)
        for slack in (0,.6,1.2,2.4,8.9,11,14):
            cur=initial.copy()
            bound=np.where(existing<=3.5,3.48+slack,np.where(existing<=9,8.95+slack,existing))
            if slack>=8.9:bound=np.maximum(existing,slack)
            for step in range(6):
                # Alternating lattice updates keep neighbouring pixels from swapping colours.
                for parity in (0,1):
                    bestscore=np.full(mask.shape,-1e9)
                    nxt=cur.copy()
                    for i in range(1,len(colors)+1):
                        support=convolve((cur==i).astype(float),np.array([[.5,2,.5],[2,0,2],[.5,2,.5]]),mode='constant')
                        score=support+hist[:,:,i-1]*.55-.14*err[:,:,i-1]+.35*(cur==i)
                        allowed=(cur==i)|(err[:,:,i-1]<=bound)
                        chosen=allowed&(score>bestscore)&mask&~guard&((xx+yy)%2==parity)
                        nxt[chosen]=i;bestscore[chosen]=score[chosen]
                    cur=nxt
            test=copy.deepcopy(entry);test['profile'][PROFILE]=encode(cur,colors)
            n=len(runs(profiles(test)[PROFILE]))
            metrics=[compare(r,test,PROFILE)[0] for r in (source,shipped)]
            passed=all(flag for m in metrics for k,flag in m['checks'].items() if k!='rectangles')
            trials.append(dict(block=block,slack=slack,rows=n,passed=passed,metrics=metrics))
            if passed and n<best_n:best,best_n=test,n
    return best,trials


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('prior',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();prior=json.loads(a.prior.read_bytes());orig,base=[json.loads((ASSETS/n).read_bytes()) for n in FILES['canopy']]
    result={}
    for entry_name,item in prior['poses'].items():
        prior['poses'][entry_name],result[entry_name]=propose(item,orig['poses'][entry_name],base['poses'][entry_name],entry_name)
        print(entry_name,len(runs(profiles(prior['poses'][entry_name])[PROFILE])),flush=True)
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'canopy-h48.json').write_text(json.dumps(prior,separators=(',',':'))+'\n',encoding='utf8')
    (a.out/'regional-search.json').write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
