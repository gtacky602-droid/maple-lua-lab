"""Compare the moving ice wave's real capsule and its screen commands on every tick."""
import argparse,gzip,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from audit_wolf_charge_geometry import runtime,HOOK
from audit_wolf_spin_inputs import setup
from check_signora_ground_art import rgba_foreground
from audit_raiden_arm_geometry import raster

OUT=Path(__file__).resolve().parents[1]/'evidence/boss-geometry/andrius-wave'
WARN='#83d7ef'
HIT={'#dbfaff','#b6ecff','#70c9e5'}
# Only these world rows can belong to the swept wave or the legacy six ice spikes.
X=np.arange(960)[None,:]+.5
Y=np.arange(440,490)[:,None]+.5
SNAPS=(1,54,89,90,123,168,169,239)

def capsule(x0,x1,y,r):
    dx=np.maximum(0,np.maximum(min(x0,x1)-X,X-max(x0,x1)))
    return dx*dx+(Y-y)**2<r*r

def layer(commands):
    return raster(commands)[440:490]

def collect(gil,version,photos):
    vm,C,ctx=runtime(gil)
    vm.eval(HOOK.replace("=='WA04'","=='WA07'"))(C)
    cases={}
    for origin,side in [(210,1),(750,-1),(480,1),(480,-1)]:
        label='WA07-'+('L' if side<0 else 'R')+'-'+str(origin)
        s,w,a=setup(C,vm,origin,side,origin+side*140,'WA07')
        if ctx:ctx.bindState(s)
        start=origin+side*70;end=start+side*650
        path=capsule(start,end,466,18);rim=path&~capsule(start,end,466,16)
        union=np.zeros_like(path);rows=[]
        for t in range(1,241):
            vm.globals().chargeHits=vm.table()
            C.step(s,1/60,vm.table());f=C.frame(s,'sprite','h64c32')
            hits=[list(v.values()) for v in vm.globals().chargeHits.values()]
            assert bool(hits)==(90<=t<=168)
            ref=capsule(*hits[0]) if hits else np.zeros_like(path)
            union|=ref
            warn=[];active=[]
            for d in f.draws.values():
                if d.kind!='rect':continue
                coords=[d.x+s.camera,d.y,d.w,d.h]
                if version=='old':
                    if d.color=='#74ddff' and d.y==478 and d.h==3 and d.w<=9:warn.append(coords)
                    if d.color in ('#74ddff','#efffff') and ((d.w,d.h) in ((44,18),(26,14)) and d.y in (462,448) or d.w==7 and d.h in (30,26,22,18,14,10) and d.y+d.h==480):active.append(coords)
                elif d.color==WARN:warn.append(coords)
                elif d.color in HIT:active.append(coords)
            mask=layer(active);preview=layer(warn)
            missing=int((ref&~mask).sum());extra=int((mask&~ref).sum())
            previewError=int((preview^(rim if t<90 else np.zeros_like(rim))).sum())
            if version!='old':assert not (extra or missing or previewError),(label,version,t,extra,missing,previewError)
            row=dict(t=t,hits=hits,miss=missing,extra=extra,previewError=previewError,warn=bool(warn),visible=int(mask.sum()),hp=a.hp,feet=[a.x,a.y])
            if ctx and (t in SNAPS or 90<=t<=168) and origin!=480:
                runs,width=ctx.fitForeground(f,5504)[:2];assert len(runs)<=5504
                row.update(width=width,runs=len(runs))
                if version=='packed' and t<=168:
                    shades={WARN} if t<90 else HIT
                    assert any(r[5] in shades for r in runs.values()),(label,t,'foreground hidden')
                if t in SNAPS:photos[version,side,t]=rgba_foreground(runs,width).crop((0,330,960,510)).resize((640,120),Image.Resampling.NEAREST)
            if t==123 and origin!=480:
                colors=np.array([[30,35,47],[240,84,68],[64,157,245],[226,236,224]],dtype='uint8')
                image=Image.fromarray(colors[ref.astype('uint8')+2*mask.astype('uint8')]);center=int(hits[0][1])
                photos[version,side,'mask']=image.crop((center-70,0,center+70,50)).resize((420,150),Image.Resampling.NEAREST)
            rows.append(row)
        assert np.array_equal(path,union)
        cases[label]=rows
    return cases

def main(before,after):
    OUT.mkdir(exist_ok=True);photos={}
    traces={ver:collect(p,ver,photos) for ver,p in [('old',before),('web',None),('packed',after)]}
    groups={}
    for k,rows in traces['packed'].items():
        old=traces['old'][k];web=traces['web'][k]
        for a,b,c in zip(old,web,rows,strict=True):
            for key in ('hp','feet','hits'):assert a[key]==b[key]==c[key],(k,key)
        groups[k]=dict(failedTicks=0,frames=len(rows),firstCue=next(r['t'] for r in rows if r['warn']),oldFirstCue=next(r['t'] for r in old if r['warn']),
          oldLastCue=max(r['t'] for r in old if r['warn']),active=[90,168],oldMissingPixelFrames=sum(r['miss'] for r in old),
          oldExtraPixelFrames=sum(r['extra'] for r in old),maxRuns=max(r.get('runs',0) for r in rows),minWidth=min((r['width'] for r in rows if 'width' in r),default=None))
    (OUT/'results.json').write_text(json.dumps({'cases':groups},indent=2)+'\n','utf8')
    (OUT/'traces.json.gz').write_bytes(gzip.compress(json.dumps(traces,separators=(',',':')).encode(),mtime=0))
    for side in (-1,1):
        sheet=Image.new('RGB',(1280,len(SNAPS)*140),'#222936');draw=ImageDraw.Draw(sheet)
        for i,t in enumerate(SNAPS):
            for j,ver in enumerate(('old','packed')):
                img=photos[ver,side,t];xy=j*640,i*140+20;sheet.paste(img,xy,img)
                draw.text((xy[0]+4,xy[1]-17),f'R{521+j} t={t}',fill='white')
        sheet.save(OUT/f'wave-{side}.png')
        mask=Image.new('RGB',(840,172),'#222936');draw=ImageDraw.Draw(mask)
        for i,v in enumerate(('old','packed')):
            mask.paste(photos[v,side,'mask'],(i*420,22));draw.text((4+i*420,3),f'R{521+i}  t=123',fill='white')
        mask.save(OUT/f'mask-{side}.png')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):p.add_argument(k,type=Path)
    a=p.parse_args();main(a.before,a.after)
