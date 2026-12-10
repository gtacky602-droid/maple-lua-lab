"""Compare just the visible articulated arms on an identical screen-space grid."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from skimage.color import rgb2lab,deltaE_ciede2000
from test_weekly_composed_tiles import instrument,pixels
from test_shouki_compact_cast_budget import setup

def samples(gil,path):
    results=[]
    for move,ticks in [('WN01',[75,90,116]),('WN02',[120,168,175])]:
        ctx,lua,tmp=instrument(gil,path);C=ctx.C;s,w,spec=setup(ctx,lua,move)
        empty=lua.table();c=w.cast
        isolate=lua.eval("""function(f) local draws={};for _,a in ipairs(f.weeklyBoss.giantArms or {})do
          for i=a.firstDraw,a.lastDraw do draws[#draws+1]=f.draws[i] end
          end;return {draws=draws} end""")
        blank=pixels(ctx.raster(lua.table_from({'draws':{}},recursive=True),640,360),640)
        for t in ticks:
            while c.t<t:C.step(s,1/60,empty)
            f=C.frame(s,'sprite','h64c32')
            sprite=pixels(ctx.raster(isolate(f),640,360),640)
            mask=np.any(np.asarray(sprite)!=np.asarray(blank),axis=2)
            assert mask.any()
            results.append((move,t,sprite,mask))
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('full',type=Path);p.add_argument('compact',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    before=samples(a.gil.resolve(),a.full.resolve());after=samples(a.gil.resolve(),a.compact.resolve())
    board=Image.new('RGB',(960,6*146),'#191d26');summary=[]
    for row,(old,new) in enumerate(zip(before,after,strict=True)):
        move,t,ref,am=old;_,_,low,bm=new
        xy=np.where(am|bm);x,y=int(xy[1].min()),int(xy[0].min());r,b=int(xy[1].max())+1,int(xy[0].max())+1
        area=am&bm
        delta=deltaE_ciede2000(rgb2lab(np.array(ref)),rgb2lab(np.array(low)))[area]
        summary.append({'move':move,'tick':t,'foregroundPixels':int(am.sum()),'silhouetteIoU':round(float(area.sum()/(am|bm).sum()),5),
                        'medianDE':round(float(np.median(delta)),3),'p95DE':round(float(np.percentile(delta,95)),3)})
        for col,image in enumerate((ref,low)):
            crop=image.crop((x,y,r,b));ratio=min(465/crop.width,122/crop.height,2)
            crop=crop.resize((round(crop.width*ratio),round(crop.height*ratio)),Image.Resampling.NEAREST)
            board.paste(crop,(col*480+4,row*146+20))
            ImageDraw.Draw(board).text((col*480+4,row*146+2),f'{move} tick {t} / '+['source rotation','compact rotation'][col])
    a.output.write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    board.save(a.output.with_suffix('.png'))
