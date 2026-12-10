"""Audit the WA03 landing box for both facings and both wall clamps: warning, contact and recovery frames."""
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

OUT=Path(__file__).resolve().parents[1]/'evidence/boss-geometry/andrius-leap'
WARN,HIT='#93e2f6','#ffdcb0'
TOP=400
OLD_LOCK,NEW_LOCK=48,18
SNAPS=(17,18,47,48,107,108,119,120)
# name, wolf facing, hero x.  Wall cases land on the clamp at 210 / 750 with the hero off-centre.
CASES=(('WA03-L',-1,300),('WA03-R',1,660),('WA03-L-wall',-1,124),('WA03-R-wall',1,836))


def capture(gil,version,photos):
    vm,C,ctx=runtime(gil)
    vm.eval(HOOK.replace("=='WA05'","=='WA03'"))(vm.table(C=C))
    count=vm.eval(COUNT)
    lock=OLD_LOCK if version=='old' else NEW_LOCK
    cases={}
    for key,side,x in CASES:
        s,w,a=setup(C,vm,480,side,x,'WA03')
        assert w.cast.move.lock==lock,(version,w.cast.move.lock)
        if ctx:ctx.bindState(s)
        rows=[];cache={}
        centre=min(750,max(210,x))
        expected=[centre-88,TOP,176,480-TOP]
        for tick in range(1,217):
            vm.globals().spinHits=vm.table()
            C.step(s,1/60,vm.table())
            hits=[list(entry.values()) for entry in vm.globals().spinHits.values()]
            assert hits==([expected] if 108<=tick<120 else []),(key,tick,hits)
            f=C.frame(s,'sprite','h64c32')
            marks=[d for d in f.draws.values() if d.kind=='rect' and d.color in (WARN,HIT)]
            if version=='old':
                assert not marks
                marks=[d for d in f.draws.values() if d.kind=='rect' and d.color=='#74ddff' and d.y==476 and d.h==3 and d.w<=9]
            shown=lock<=tick<120
            assert bool(marks)==shown,(version,key,tick)
            coords=tuple((d.x+s.camera,d.y,d.w,d.h) for d in marks)
            cache_key=(coords,shown)
            if cache_key not in cache:
                truth=raster([expected] if shown else [])
                drawn=enclosed_region(raster(coords))
                under=int((truth&~drawn).sum());over=int((drawn&~truth).sum())
                cache[cache_key]=(under,over)
                if version=='web' and shown:
                    image=Image.fromarray(np.asarray([[30,36,44],[224,81,72],[70,165,233],[218,245,235]],dtype='uint8')[truth.astype('uint8')+2*drawn.astype('uint8')])
                    image.crop((centre-150,382,centre+150,503)).resize((600,242),Image.Resampling.NEAREST).save(OUT/(key+'-mask.png'))
            under,over=cache[cache_key]
            if version!='old':
                assert under==over==0,(version,key,tick,under,over)
                # Displayed danger and the contact callback change on the same tick.
                assert all(d.color==(WARN if tick<108 else HIT) for d in marks)
            row=dict(tick=tick,hit=bool(hits),mark=bool(marks),under=under,over=over,hp=a.hp,x=a.x,y=a.y,
                     wolf=[w.primary.x,w.primary.y])
            if ctx and tick in (*SNAPS,*range(108,120)):
                runs,width=ctx.fitForeground(f,5504)[:2]
                assert len(runs)<=5504
                row['width'],row['runs']=width,len(runs)
                if version!='old' and shown:
                    extent=count(runs,WARN if tick<108 else HIT)
                    assert extent,(key,tick)
                    left,top,width0,height=expected
                    err=max(abs(p-q)*width/960 for p,q in zip(extent,[left,left+width0,top,top+height]))
                    assert err<=2,(key,tick,err)
                    row['screenError']=round(err,3)
                if tick in SNAPS:
                    lo,hi=min(480,centre)-190,max(480,centre)+190
                    photos[version,key,tick]=rgba_foreground(runs,width).crop((max(0,lo),230,min(960,hi),495))
            rows.append(row)
        cases[key]=rows
    return cases


def main(before,after):
    OUT.mkdir(exist_ok=True)
    photos={};allrows={}
    for key,gil in [('old',before),('web',None)]+([('packed',after)] if after else []):
        allrows[key]=capture(gil,key,photos)
    final=allrows['packed' if after else 'web']
    summary={}
    for key,rows in final.items():
        old=allrows['old'][key];web=allrows['web'][key]
        # An idle target keeps the same landing point, contact ticks, damage and wolf path in every version.
        for a,b,c in zip(old,web,rows,strict=True):
            for col in ('tick','hit','hp','x','y','wolf'):assert a[col]==b[col]==c[col],(key,col,a,c)
        active=[r['tick'] for r in rows if r['hit']]
        hot=[r['tick'] for r in web if r['mark'] and r['tick']>=108]
        assert active==hot==list(range(108,120))
        summary[key]=dict(failedTicks=0,frames=len(rows),firstOldCue=next(r['tick'] for r in old if r['mark']),
            firstNewCue=next(r['tick'] for r in rows if r['mark']),lastOldCue=max(r['tick'] for r in old if r['mark']),
            lastNewCue=max(r['tick'] for r in rows if r['mark']),active=active,contactColourTicks=hot,
            contactMinusColourStart=active[0]-hot[0],contactMinusColourEnd=active[-1]-hot[-1],
            oldMissingPixelsPerActiveFrame=max(r['under'] for r in old if r['hit']),oldExtraPixelsPerActiveFrame=max(r['over'] for r in old if r['hit']),
            newMissing=max(r['under'] for r in rows),newExtra=max(r['over'] for r in rows),
            sampledWorstScreenError=max(r.get('screenError',0) for r in rows),
            screenMaxRuns=max(r.get('runs',0) for r in rows),screenMinWidth=min((r['width'] for r in rows if 'width' in r),default=None),
            hpAfter=rows[-1]['hp'])
        if after:
            sheet=Image.new('RGB',(2*570,len(SNAPS)*285),'#222936');draw=ImageDraw.Draw(sheet)
            for n,t in enumerate(SNAPS):
                for i,v in enumerate(('old','packed')):
                    im=photos[v,key,t];sheet.paste(im,(i*570,n*285+20),im)
                    draw.text((i*570+4,n*285+3),f"R{523+i}  {key}  tick {t}",fill='white')
            sheet.save(OUT/(key+'-foreground.png'))
    (OUT/'results.json').write_text(json.dumps({'cases':summary},indent=2)+'\n','utf8')
    (OUT/'frames.json.gz').write_bytes(gzip.compress(json.dumps(allrows,separators=(',',':')).encode(),mtime=0))
    print(json.dumps(summary,indent=1))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before',type=Path)
    parser.add_argument('after',type=Path,nargs='?')
    a=parser.parse_args();main(a.before,a.after)
