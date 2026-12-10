"""Offline protected palette cleanup experiments for the Canopy chapter boss."""
import argparse
import json
from pathlib import Path
from hashlib import sha256

import numpy as np
from scipy.ndimage import binary_erosion
from skimage.color import deltaE_ciede2000,rgb2lab
from audit_boss_raster import compare, render, runs

# Face landmarks and the centre seam of the cap on the six supplied poses,
# in fractions of each independently sampled bounding box.
LANDMARKS={
 'idle':[(.293,.543,.445,.696),(.477,.124,.535,.172)],
 'sporeWarning':[(.63,.48,.757,.594),(.562,.229,.611,.281)],
 'sporeRelease':[(.628,.478,.748,.596),(.521,.236,.584,.286)],
 'jump':[(.43,.531,.548,.637),(.411,.215,.473,.267)],
 'landing':[(.472,.548,.565,.658),(.468,.171,.532,.232)],
 'recover':[(.388,.532,.526,.651),(.402,.187,.468,.248)]}

def locked_mask(pose,mask):
    h,w=mask.shape
    lock=mask & ~binary_erosion(mask,structure=np.ones((3,3)),border_value=0)
    for l,t,r,b in LANDMARKS[pose]:
        lock[int(t*h):int(np.ceil(b*h)),int(l*w):int(np.ceil(r*w))]=True
    last=int(np.flatnonzero(mask.any(axis=1))[-1])
    lock[max(0,last-1):]=True
    return lock & mask

def merge_runs(index,palette):
    result=[];previous={}
    for y,row in enumerate(index):
        cut=np.r_[0,np.flatnonzero(row[1:]!=row[:-1])+1,len(row)]
        current={}
        for l,r in zip(cut[:-1],cut[1:]):
            value=int(row[l])
            if value<0:continue
            key=(int(l),int(r-l),value)
            run=previous.get(key)
            if run is None:
                run=[int(l),y,int(r-l),1,palette[value]]
                result.append(run)
            else:run[3]+=1
            current[key]=run
        previous=current
    return result

def simplify(original,pose,penalty,max_delta,block=0,tail=0):
    rgba=render(original,runs(original));mask=rgba[:,:,3]!=0
    rgb=rgba[:,:,:3]
    palette,labels=np.unique(rgb[mask],axis=0,return_inverse=True)
    labs=rgb2lab(palette.reshape(1,-1,3))[0]
    distance=deltaE_ciede2000(labs[:,None,:],labs[None,:,:])
    labels=labels.reshape(-1)
    orig=np.full(mask.shape,-1,dtype=np.int16);orig[mask]=labels
    lock=locked_mask(pose,mask)
    colors=np.arange(len(palette))
    yy,xx=np.indices(mask.shape)
    result=orig.copy()
    if block:
        for top in range(0,len(mask),block):
            for left in range(0,mask.shape[1],block):
                sl=np.s_[top:top+block,left:left+block]
                area=mask[sl]&~lock[sl]
                cells=orig[sl][area]
                if len(cells)<2:continue
                # Pick the palette entry covering most of the cell under the colour
                # bound; use mean colour distance as the tie breaker.
                differences=distance[cells]
                good=differences<=max_delta
                winner=np.lexsort((np.minimum(differences,max_delta).sum(axis=0),-good.sum(axis=0)))[0]
                yy2,xx2=np.where(area)
                accepted=good[:,winner]
                result[top+yy2[accepted],left+xx2[accepted]]=winner
    relaxed=np.zeros_like(mask)
    for iteration in range(15):
        if tail and iteration==7:
            # Reserve fewer than five percent of opaque pixels for especially
            # isolated shades; the displayed-grid gate is still checked afterwards.
            y,x=np.nonzero(mask&~lock)
            padded=np.pad(result,1,constant_values=-1)
            scores=np.zeros((len(y),len(colors)))
            for dy,dx in [(-1,0),(0,-1),(1,0),(0,1)]:
                n=padded[y+1+dy,x+1+dx];scores+=(n[:,None]==colors)
            dist=distance[orig[y,x]]
            scores[dist>max_delta+8]=-1000
            scores-=dist*.02
            win=scores.argmax(axis=1);ids=np.arange(len(y))
            profit=scores[ids,win]-scores[ids,result[y,x]]
            allowed=ids[(dist[ids,win]>max_delta)&(profit>0)]
            cap=round(tail*mask.sum())
            chosen=allowed[np.argsort(-profit[allowed],kind='stable')[:cap]]
            relaxed[y[chosen],x[chosen]]=True
        count=0
        for parity in range(2):
            active=(~lock & mask & ((xx+yy)%2==parity))
            y,x=np.nonzero(active)
            padded=np.pad(result,1,constant_values=-1)
            costs=np.square(distance[orig[y,x]]/penalty)
            for dy,dx in [(-1,0),(0,-1),(1,0),(0,1)]:
                neighbour=padded[y+1+dy,x+1+dx]
                costs+=(neighbour[:,None]!=colors[None,:])*(neighbour[:,None]>=0)
            costs[distance[orig[y,x]]>(max_delta+8*relaxed[y,x])[:,None]]=np.inf
            take=costs.argmin(axis=1)
            old=result[y,x]
            replace=costs[np.arange(len(y)),take]+1.e-8<costs[np.arange(len(y)),old]
            result[y[replace],x[replace]]=take[replace]
            count+=int(replace.sum())
        if not count and (not tail or iteration>=7):break
    assert np.array_equal(result[lock],orig[lock]) and np.array_equal(result<0,orig<0)
    css=['#'+bytes(c).hex() for c in palette]
    grid={'width':original['width'],'height':original['height'],'runs':merge_runs(result,css)}
    return grid,int(lock.sum())

def generate(source,dest):
    data=json.loads(source.read_text(encoding='utf8')); dest.mkdir(exist_ok=True,parents=True)
    records={}
    for name,params in {'soft':(4.0,6.5,8.0),'balanced':(8.0,8.9,11.9),'bounded':(32.0,8.99,11.99),'blocks':(32,8.99,11.99,5,0),'tail':(32,8.99,11.99,5,.036),'strong':(16.0,13,16)}.items():
        out={**data,'poses':{}};rows=[]
        for pose,metadata in data['poses'].items():
            target={k:v for k,v in metadata.items() if k!='profile'}
            target['profiles']={}
            for quality,g in metadata['profile'].items():
                if quality=='legacy':
                    target['profiles'][quality]=g
                    continue
                new,protected=simplify(g,pose,params[0],params[1] if quality=='h48c32' else params[2],*params[3:])
                target['profiles'][quality]=new
                rec,_=compare(metadata,target,quality)
                rows.append({'pose':pose,'profile':quality,'protectedPixels':protected,**rec})
            out['poses'][pose]=target
        file=dest/(name+'.json'); file.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
        records[name]={'sha256':sha256(file.read_bytes()).hexdigest(),'rows':rows}
    (dest/'quality.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf8')
    return records

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    for name,r in generate(a.source,a.out).items():
        for x in r['rows']:
            if x['pose']=='idle': print(name,x['profile'],x['rectanglesAfter'],x['deltaEMedian'],x['deltaEP95'])
