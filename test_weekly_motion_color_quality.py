"""Measure changed source pixels and alpha, plus final h48/h32 foreground crops."""
import argparse
import json
from pathlib import Path
import numpy as np
from skimage.color import rgb2lab,deltaE_ciede2000
from PIL import Image,ImageDraw
from test_weekly_composed_tiles import instrument
from test_weekly_pose_native_profiles import test


def array(profile):
    out=np.zeros((profile.height,profile.width,4),dtype=np.uint8)
    for r in profile.runs.values():
        x,y,w,h=[int(r[i]) for i in range(1,5)]
        out[y:y+h,x:x+w]=[*bytes.fromhex(r[5][1:7]),255]
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('full',type=Path);p.add_argument('low',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    ctx,lua,tmp=instrument(a.gil.resolve(),a.low.resolve())
    data={'source':{},'crops':{}}
    for part in ('breath-body','claw','head'):
        art=ctx.C.dvalinWeeklyArt[part]
        orig=art.profiles.h32c16;chosen=ctx.C.weeklyMotionGrid(art)
        first,second=array(orig),array(chosen)
        mask=first[:,:,3]>0
        assert np.array_equal(mask,second[:,:,3]>0)
        y,x=np.indices(mask.shape)
        neighbours=np.ones(mask.shape,dtype=bool)
        for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
            neighbours &= np.roll(mask,(dy,dx),axis=(0,1))
        protection=((x<orig.width*.30)&(y>orig.height*.24)&(y<orig.height*.67))|~neighbours|(x==0)|(x==orig.width-1)|(y==0)|(y==orig.height-1)
        d=np.any(first!=second,axis=2)
        assert not (d&protection).any()
        data['source'][part]={'width':orig.width,'height':orig.height,'opaqueCells':int(mask.sum()),'changedInteriorCells':int(d.sum()),
                              'changedProtectedCells':0,'alphaIoU':1}
    board=Image.new('RGB',(960,760),'#202833')
    for band,(boss,move,ticks) in enumerate([('andrius','WA10',[96,108,180]),('dvalin','WD03',[75,90,180])]):
        high=test(a.gil.resolve(),a.full.resolve(),boss,move,ticks)
        low=test(a.gil.resolve(),a.low.resolve(),boss,move,ticks)
        data['crops'][move]=[]
        for col,((_,h,_),(r,l,_)) in enumerate(zip(high,low,strict=True)):
            box=(180,180,500,345) if move=='WD03' else (192,170,512,335)
            x=320*col;y=band*380
            ref,new=h.crop(box),l.crop(box)
            board.paste(ref,(x,y+22));board.paste(new,(x,y+211))
            draw=ImageDraw.Draw(board)
            draw.text((x+5,y+3),f'{move} / {r["tick"]} / full-color')
            draw.text((x+5,y+191),f'{move} / {r["tick"]} / selected 640 grid')
            u,v=np.array(ref),np.array(new)
            mask=np.any(u!=0,axis=2)|np.any(v!=0,axis=2)
            diff=deltaE_ciede2000(rgb2lab(u),rgb2lab(v))[mask]
            data['crops'][move].append({'tick':r['tick'],'crop':box,'visibleOrFloorPixels':int(mask.sum()),
              'changedPixels':int(np.any(u!=v,axis=2).sum()),'medianDeltaE':round(float(np.median(diff)),3),'p95DeltaE':round(float(np.percentile(diff,95)),3)})
    a.out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8');board.save(a.out.with_suffix('.png'))
