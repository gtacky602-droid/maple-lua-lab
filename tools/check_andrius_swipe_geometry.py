"""Audit both swipe facings, including warning, active, and recovery frames."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_geometry import HOOK,COUNT
from audit_wolf_spin_inputs import setup
from audit_raiden_arm_geometry import raster,enclosed_region
from check_signora_ground_art import rgba_foreground

OUT=Path(__file__).resolve().parents[1]/'evidence/boss-geometry/andrius-swipe'
WARN,HIT='#a0e9fb','#ffdfa1'
SNAPS=(1,35,36,59,60,71,72)


def capture(gil,version,photos):
    vm,C,ctx=runtime(gil)
    vm.eval(HOOK.replace("=='WA05'","=='WA01'"))(vm.table(C=C))
    count=vm.eval(COUNT)
    cases={}
    for side in (-1,1):
        key='WA01-'+('L' if side<0 else 'R')
        s,w,a=setup(C,vm,480,side,480+side*98,'WA01')
        if ctx:ctx.bindState(s)
        rows=[];cache={}
        expected=[min(480+side*20,480+side*176),410,156,70]
        for tick in range(1,139):
            vm.globals().spinHits=vm.table()
            C.step(s,1/60,vm.table())
            hits=[list(entry.values()) for entry in vm.globals().spinHits.values()]
            assert hits==([expected] if 60<=tick<72 else [])
            f=C.frame(s,'sprite','h64c32')
            marks=[d for d in f.draws.values() if d.kind=='rect' and d.color in (WARN,HIT)]
            if version=='old':
                marks=[d for d in f.draws.values() if d.kind=='rect' and d.color=='#74ddff' and d.y==476 and d.h==3 and d.w<=9]
            coords=tuple((d.x+s.camera,d.y,d.w,d.h) for d in marks)
            ref=expected if tick<72 else None
            cache_key=(coords,bool(ref))
            if cache_key not in cache:
                truth=raster([expected] if ref else [])
                drawn=enclosed_region(raster(coords))
                under=int((truth&~drawn).sum());over=int((drawn&~truth).sum())
                cache[cache_key]=(under,over)
                if tick==60 or tick==1 and version!='old':
                    image=Image.fromarray(np.asarray([[30,36,44],[224,81,72],[70,165,233],[218,245,235]],dtype='uint8')[truth.astype('uint8')+2*drawn.astype('uint8')])
                    if version!='old':image.crop((275,382,688,503)).resize((826,242),Image.Resampling.NEAREST).save(OUT/(key+'-mask.png'))
            under,over=cache[cache_key]
            if version!='old':
                assert under==over==0
                assert all(d.color==(WARN if tick<60 else HIT) for d in marks)
            row=dict(tick=tick,hit=bool(hits),mark=bool(marks),under=under,over=over,hp=a.hp,x=a.x,y=a.y)
            if ctx and tick in (*SNAPS,*range(60,72)):
                runs,width=ctx.fitForeground(f,5504)[:2]
                assert len(runs)<=5504
                row['width'],row['runs']=width,len(runs)
                if version!='old' and tick<72:
                    extent=count(runs,WARN if tick<60 else HIT)
                    assert extent
                    left,top,width0,height=expected
                    err=max(abs(x-y)*width/960 for x,y in zip(extent,[left,left+width0,top,top+height]))
                    assert err<=2,(key,tick,err)
                    row['screenError']=round(err,3)
                if tick in SNAPS:photos[version,key,tick]=rgba_foreground(runs,width).crop((245,310,720,495))
            rows.append(row)
        cases[key]=rows
    return cases


def main(before,after):
    OUT.mkdir(exist_ok=True)
    photos={};allrows={}
    for key,gil in [('old',before),('web',None),('packed',after)]:
        allrows[key]=capture(gil,key,photos)
    summary={}
    for key,rows in allrows['packed'].items():
        old=allrows['old'][key];web=allrows['web'][key]
        for a,b,c in zip(old,web,rows,strict=True):
            for col in ('tick','hit','hp','x','y'):assert a[col]==b[col]==c[col]
        summary[key]=dict(failedTicks=0,frames=len(rows),firstOldCue=next(r['tick'] for r in old if r['mark']),
            firstNewCue=next(r['tick'] for r in rows if r['mark']),active=[r['tick'] for r in rows if r['hit']],
            oldMissingPixelsPerActiveFrame=max(r['under'] for r in old if r['hit']),oldExtraPixelsPerActiveFrame=max(r['over'] for r in old if r['hit']),
            newMissing=max(r['under'] for r in rows),newExtra=max(r['over'] for r in rows),sampledWorstScreenError=max(r.get('screenError',0) for r in rows),
            screenMaxRuns=max(r.get('runs',0) for r in rows))
        sheet=Image.new('RGB',(950,len(SNAPS)*205),'#222936');draw=ImageDraw.Draw(sheet)
        for n,t in enumerate(SNAPS):
            for i,v in enumerate(('old','packed')):
                im=photos[v,key,t];sheet.paste(im,(i*475,n*205+20),im)
                draw.text((i*475+4,n*205+3),f"R{520+i}  {key}  tick {t}",fill='white')
        sheet.save(OUT/(key+'-foreground.png'))
    (OUT/'results.json').write_text(json.dumps({'cases':summary},indent=2)+'\n','utf8')
    (OUT/'frames.json.gz').write_bytes(gzip.compress(json.dumps(allrows,separators=(',',':')).encode(),mtime=0))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):parser.add_argument(k,type=Path)
    a=parser.parse_args();main(a.before,a.after)
