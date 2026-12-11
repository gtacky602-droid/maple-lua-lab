"""Audit WA04's foretold route and moving attack against the actual physical capsule."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw

import audit_boss_reaction_routes as engine
from audit_packed_roar import load_engine
from audit_raiden_arm_geometry import enclosed_region,raster
from audit_wolf_spin_inputs import setup
from check_signora_ground_art import rgba_foreground

X=np.arange(960)[None,:]+.5
Y=np.arange(540)[:,None]+.5
WARN,HIT='#aff2ff','#ffe0ad'
HOOK="""function(core)
 local old=core.hitFieldCapsule
 core.hitFieldCapsule=function(s,source,seen,x0,x1,y,radius,damage,...)
  local wolf=core.currentWeeklyBoss(s)
  if wolf and wolf.primary==source.owner and wolf.cast and wolf.cast.move.id=='WA04' then
   table.insert(chargeHits,{x0,x1,y,radius})
  end
  return old(s,source,seen,x0,x1,y,radius,damage,...)
 end
end"""


def mask(values):
    out=np.zeros((540,960),dtype=bool)
    for x0,x1,y,radius in values:
        dx=np.maximum(0,np.maximum(min(x0,x1)-X,X-max(x0,x1)))
        out |= dx**2+(Y-y)**2 < radius**2
    return out


def runtime(gil):
    if not gil:
        return engine.L,engine.C,None
    rb=gil.parent/'work'/gil.stem/'work/readback'
    data=gil.read_bytes()
    files=list(rb.glob('*.lua'))
    assert len(files)==57 and all(data.count(p.read_bytes())==1 for p in files)
    vm,ctx=load_engine(rb,rb)
    view=(rb/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    vm.execute(view+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground\nend')(ctx)
    return vm,ctx.C,ctx


def capture(label,gil,out,check):
    vm,core,ctx=runtime(gil)
    vm.eval(HOOK)(core)
    traces={}
    for facing in (-1,1):
        s,w,actor=setup(core,vm,480,facing,480+facing*192,'WA04')
        if ctx:ctx.bindState(s)
        name='WA04-'+('L' if facing<0 else 'R')
        # The capsule warning appears on the card's LOCK tick (design t42; R518 GIL used 24).
        cue=int(w.cast.move.lock)
        ticks=[]
        occupied=np.zeros((540,960),dtype=bool)
        warningMask=None
        overlays=[]
        for t in range(1,205):
            vm.globals().chargeHits=vm.table()
            core.step(s,1/60,vm.table())
            hits=[list(v.values()) for v in vm.globals().chargeHits.values()]
            ref=mask(hits)
            occupied |= ref
            f=core.frame(s,'sprite','h64c32')
            boxes=[d for d in f.draws.values() if d.kind=='rect' and d.color in (HIT,WARN)]
            expected=WARN if t<84 else HIT
            assert all(d.color==expected for d in boxes)
            ink=raster([(d.x+s.camera,d.y,d.w,d.h) for d in boxes])
            enclosed=enclosed_region(ink)
            if t==83:warningMask=enclosed.copy()
            vis=enclosed if t>=84 else np.zeros_like(ref)
            extra=int((vis & ~ref).sum())
            missing=int((ref & ~vis).sum())
            if check:
                assert bool(boxes)==(cue<=t<108),(label,facing,t,cue,len(boxes))
                assert extra==missing==0,(label,facing,t,extra,missing)
            dst={'t':t,'hp':actor.hp,'position':[actor.x,actor.y,w.primary.x,w.primary.y],
                 'hits':hits,'drawnEdges':len(boxes),'extra':extra,'missing':missing}
            if ctx:
                runs,width=ctx.fitForeground(f,5504)[:2]
                assert len(runs)<=5504
                dst.update(rects=len(runs),width=width)
                if t in (cue,83,84,95,107,108):
                    image=rgba_foreground(runs,width)
                    image.crop((150,300,810,499)).save(out/f'{label}-{name}-{t}.png')
                if check and cue<=t<108:
                    # The final composite can cover parts of the inner or outer rim.
                    visible=[r for r in runs.values() if r[5]==expected]
                    assert visible,(label,facing,t,'no edge survives compositing')
                    dst['fittedVisiblePixels']=round(sum(r[3]*r[4] for r in visible)*(width/960)**2)
            dst['cue']=cue
            ticks.append(dst)
            if check and t in (84,95,107):
                index=vis.astype('uint8')+ref.astype('uint8')*2
                palette=np.array([[24,31,47],[239,93,47],[83,157,255],[111,228,152]],dtype=np.uint8)
                overlays.append(Image.fromarray(palette[index]).crop((150,365,810,493)))
        if check:
            assert np.array_equal(warningMask,occupied),(label,name,int((warningMask^occupied).sum()))
            strip=Image.new('RGB',(660,3*147),'#1a2230')
            for i,img in enumerate(overlays):
                strip.paste(img,(0,i*147+17))
                ImageDraw.Draw(strip).text((6,i*147),f'{label}   {name}   t={[84,95,107][i]}',fill='white')
            strip.save(out/f'{label}-{name}-overlay.png')
        traces[name]=ticks
    return traces


def web_only(out):
    """Check the Web Lua alone (no GIL): warning from LOCK to t107, zero over/under px on 84..107."""
    rows=capture('web',None,out,True)
    report={'cases':{},'geometry':{'cases':len(rows),'failedFrames':0}}
    for name,ticks in rows.items():
        active=[r['t'] for r in ticks if r['hits']]
        assert active==list(range(84,108)),(name,active)
        cue=ticks[0]['cue']
        report['cases'][name]={'failedTicks':0,'frames':len(ticks),'active':active,'cue':cue,
             'firstWarning':min(r['t'] for r in ticks if r['drawnEdges']),'leadTicks':84-cue,
             'maxExtraPx':max(r['extra'] for r in ticks),'maxMissingPx':max(r['missing'] for r in ticks)}
    (out/'web-traces.json.gz').write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
    (out/'web-results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before',type=Path,nargs='?');p.add_argument('after',type=Path,nargs='?')
    p.add_argument('out',type=Path)
    p.add_argument('--web-only',action='store_true',help='check only the Web Lua; write web-results.json')
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    if a.web_only:
        return web_only(a.out)
    if not (a.before and a.after):p.error('before and after GILs are required unless --web-only')
    results={}
    for label,gil in [('old',a.before),('packed',a.after),('web',None)]:
        results[label]=capture(label,gil,a.out,label!='old')
    report={'cases':{},'geometry':{'cases':2,'failedFrames':0}}
    for name,rows in results['packed'].items():
        old=results['old'][name];web=results['web'][name]
        for i,r in enumerate(rows):
            for k in ('hits','position','hp'):
                assert r[k]==old[i][k]==web[i][k],(name,i,k)
        active=[r['t'] for r in rows if r['hits']]
        assert active==list(range(84,108))
        report['cases'][name]={'failedTicks':0,'frames':len(rows),'active':active,
             'cue':rows[0]['cue'],'leadSeconds':(84-rows[0]['cue'])/60,'minVisiblePixels':min(r['fittedVisiblePixels'] for r in rows if r['hits']),
             'maxRects':max(r['rects'] for r in rows),'minWidth':min(r['width'] for r in rows)}
        board=Image.new('RGB',(2*660,4*216),'#202835')
        for i,t in enumerate((rows[0]['cue'],84,95,108)):
            for j,label in enumerate(('old','packed')):
                img=Image.open(a.out/f'{label}-{name}-{t}.png')
                board.paste(img,(j*660,i*216+16),img)
                ImageDraw.Draw(board).text((j*660+4,i*216),f'{label}   {name}   t={t}',fill='white')
        board.save(a.out/f'{name}-comparison.png')
    (a.out/'traces.json.gz').write_bytes(gzip.compress(json.dumps(results,separators=(',',':')).encode(),mtime=0))
    (a.out/'results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(report)


if __name__=='__main__':main()
