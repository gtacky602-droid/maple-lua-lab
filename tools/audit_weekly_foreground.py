"""Measure the slot cost of native foregrounds and partition one exact raster by colour."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image,ImageColor
from scipy.ndimage import label
from audit_native_azhdaha import FIXTURE
from audit_packed_roar import load_engine
from runtime import native


SETUP = """function(ctx)
 local C=ctx.C
 function ctx.standard(spec)
  local s=C.new(12)
  ctx.bindState(s)
  C.action(s,'story_start');C.enterStoryNode(s,spec.node)
  local w,actual=C.currentWeeklyBoss(s)
  assert(w and actual.id==spec.id)
  return s,w
 end
 function ctx.probe(s,w)
  local f=C.frame(s,'sprite','h64c32')
  local runs,width=ctx.fit(f,5504)
  return {move=w.cast and (w.cast.id or (w.cast.move and w.cast.move.id)),width=width,
   fitted=#runs,raw640=#ctx.raster(f,640,360)}
 end
 function ctx.snapshot(s)
  local f=C.frame(s,'sprite','h64c32')
  local rows={}
  for i,d in ipairs(f.draws) do
   rows[i]={kind=d.kind,source=d.source,asset=d.asset,color=d.color,x=d.x,y=d.y,w=d.w,h=d.h,text=d.text}
  end
  return f,rows
 end
 function ctx.select(s,f,indices,terrain,width)
  local saved,platforms=f.draws,s.platforms
  f.draws={};for _,i in ipairs(indices) do f.draws[#f.draws+1]=saved[i] end
  if not terrain then s.platforms={} end
  local runs=ctx.raster(f,width,width*9/16)
  f.draws,s.platforms=saved,platforms
  return runs
 end
end"""


def partition(grid, reverse=False):
    # Adjacent equal spans of a colour can be sent to one opaque rect control.
    image=grid.T if reverse else grid
    by_color=defaultdict(list)
    previous={}
    for y,row in enumerate(image):
        edges=np.r_[0,np.flatnonzero(row[1:]!=row[:-1])+1,len(row)]
        current={}
        for left,right in zip(edges,edges[1:]):
            color=int(row[left])
            if not color: continue
            key=(int(left),int(right),color)
            box=previous.get(key)
            if box is None:
                box=[int(left),y,int(right-left),1,color]
                by_color[color].append(box)
            else:
                box[3]+=1
            current[key]=box
        previous=current
    if reverse:
        for boxes in by_color.values():
            for box in boxes:
                x,y,w,h,c=box
                box[:]=y,x,h,w,c
    return by_color


def rasterize(runs, width):
    colors=['transparent']
    ids={}
    pixels=np.zeros((width*9//16,width),dtype=np.int32)
    for box in runs.values():
        x,y,w,h,c=[box[i] for i in range(1,6)]
        if c not in ids:
            ids[c]=len(colors)
            colors.append(c)
        x0,x1,y0,y1=[round(n*width/960) for n in (x,x+w,y,y+h)]
        pixels[y0:y1,x0:x1]=ids[c]
    return pixels,colors


def lossless(runs,width,out):
    grid,colors=rasterize(runs,width)
    h,v=partition(grid),partition(grid,True)
    assert sum(map(len,h.values()))==len(runs)
    chosen=[box for c in h for box in min((h[c],v[c]),key=len)]
    recon=np.zeros_like(grid)
    for x,y,w,height,c in chosen:
        assert not recon[y:y+height,x:x+w].any()
        recon[y:y+height,x:x+w]=c
    assert np.array_equal(grid,recon)
    palette=np.array([(0,0,0,0)]+[ImageColor.getcolor(c,'RGBA') for c in colors[1:]],dtype=np.uint8)
    rgba=palette[grid]
    Image.fromarray(rgba).save(out/f'foreground-{width}.png')
    return dict(native=len(runs),vertical=sum(map(len,v.values())),mixed=len(chosen),
                componentLowerBound=sum(label(grid==c)[1] for c in h),
                changedPixels=0,rgbaSHA256=hashlib.sha256(rgba.tobytes()).hexdigest())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    lua,ctx=load_engine(a.readback,a.readback)
    view=(a.readback/'MapleView.lua').read_text(encoding='utf8')
    marker='local workshop,workshopIndex=nil,1'
    assert view.count(marker)==1
    lua.execute(view.split(marker)[0]+'ctx.bindState=function(v)s=v end;ctx.fit=fitForeground;ctx.raster=raster;ctx.cold=function() lastWidth,lastBudget,probeIn=640,0,0 end\nend')(ctx)
    lua.eval(SETUP)(ctx)
    fixture=lua.eval(FIXTURE)
    def cast(key,tick):
        spec=next(v for v in ctx.refs[547].values() if v.controller=='azhdaha')
        state,slot,*_=fixture(ctx,spec,key,1)
        for _ in range(tick): ctx.C.step(state,1/60,lua.table())
        return state,slot
    report={}
    # The first call must start with the native fitter's normal width of 640.
    state,slot=cast('WZ11.cryo',0)
    detail=report['WZ11.cryo@0']=native(ctx.probe(state,slot))
    frame,cmd=ctx.snapshot(state)
    commands=native(cmd)
    detail['commands']=commands
    all_ids=list(range(1,len(cmd)+1))
    def subset(indices,terrain,width):
        return ctx.select(state,frame,lua.table_from(indices),terrain,width)
    # Assert the authored command groups so later art revisions cannot silently
    # attribute the cost of another sprite or effect to this boss.
    assert commands[0]['source']=='azhdaha-idle-source-v1.png'
    assert commands[5]['source']=='traveler-idle-source-v3.png'
    assert len(commands)==27 and all(d.get('color')=='#fff0b6' for d in commands[7:17])
    groups={'body':[1], 'portal':list(range(2,6)), 'traveler':[6],
            'worldUI':[7,*range(18,28)], 'warning':list(range(8,18)), 'floor':[]}
    assert sorted(i for indices in groups.values() for i in indices)==all_ids
    for width in (detail['width'],640):
        detail[str(width)]=lossless(subset(all_ids,True,width),width,a.out)
        groups_out={}
        for group,indices in groups.items():
            remain=[i for i in all_ids if i not in indices]
            only=len(subset(indices,group=='floor',width))
            without=len(subset(remain,group!='floor',width))
            groups_out[group]=dict(alone=only,omitted=without,
                                   removalDifference=detail[str(width)]['native']-without)
        detail[str(width)]['layers']=groups_out
    s2,w2=cast('WZ07',95)
    ctx.cold()
    report['WZ07@95']=native(ctx.probe(s2,w2))
    rosters={}
    for spec in ctx.refs[547].values():
        s,w=ctx.standard(spec)
        samples={}
        for tick in range(181):
            if tick>0: ctx.C.step(s,1/60,lua.table())
            if tick in (0,60,180):
                ctx.cold()
                samples[tick]=native(ctx.probe(s,w))
        rosters[spec.controller]=samples
    assert len(rosters)==16
    report['starts']=rosters
    report['sha256']={name:hashlib.sha256((a.readback/name).read_bytes()).hexdigest()
                      for name in ('MapleView.lua','MapleLogic010.lua')}
    assert detail['width']==176 and detail['fitted']==5233 and detail['raw640']==11776
    assert report['WZ07@95']['fitted']==5499
    assert detail['640']['componentLowerBound']>5504
    (a.out/'measurements.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
