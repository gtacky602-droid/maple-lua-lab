"""Audit spin contacts against the displayed attack rectangle and capture packed foreground."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from audit_packed_roar import load_engine
from audit_raiden_arm_geometry import raster, enclosed_region
from audit_wolf_spin_inputs import setup
from check_signora_ground_art import rgba_foreground

WARN, HIT = '#85e5ff','#ffe5bf'
SAMPLES=(1,24,83,84,96,107,108)
HOOK="""function(ctx)
 local old=ctx.C.hitFieldArea
 ctx.C.hitFieldArea=function(s,source,seen,left,right,top,damage,bottom,...)
  local wolf=ctx.C.currentWeeklyBoss(s)
  if wolf and wolf.cast and wolf.cast.move.id=='WA05' and source.owner==wolf.primary then
   table.insert(spinHits,{left,top,right-left,(bottom or source.y)-top})
  end
  return old(s,source,seen,left,right,top,damage,bottom,...)
 end
end"""
COUNT="""function(runs,shade)
 local left,right,top,bottom=960,-1,540,-1
 for _,r in ipairs(runs)do if r[5]==shade then
  left=math.min(left,r[1]);right=math.max(right,r[1]+r[3])
  top=math.min(top,r[2]);bottom=math.max(bottom,r[2]+r[4])
 end end
 if right>left then return left,right,top,bottom end
end"""


def capture(gil,out,new):
    rb=gil.parent/'work'/gil.stem/'work/readback'
    data=gil.read_bytes()
    files=list(rb.glob('*.lua'))
    assert len(files)==57 and all(data.count(p.read_bytes())==1 for p in files)
    vm,ctx=load_engine(rb,rb)
    view=(rb/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    vm.execute(view+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground\nend')(ctx)
    vm.eval(HOOK)(ctx)
    count=vm.eval(COUNT)
    result={}
    for facing in (-1,1):
        s,w,actor=setup(ctx.C,vm,480,facing,480)
        ctx.bindState(s)
        records=[]
        for t in range(1,193):
            vm.globals().spinHits=vm.table()
            ctx.C.step(s,1/60,vm.table())
            f=ctx.C.frame(s,'sprite','h64c32')
            hits=[list(i.values()) for i in vm.globals().spinHits.values()]
            boxes=[[d.x+s.camera,d.y,d.w,d.h] for d in f.draws.values() if d.kind=='rect' and d.color==HIT]
            active=raster(hits)
            visible=enclosed_region(raster(boxes))
            missing=int((active & ~visible).sum())
            extra=int((visible & ~active).sum())
            if new:assert not (missing or extra),(t,missing,extra)
            runs,width=ctx.fitForeground(f,5504)[:2]
            assert len(runs)<=5504
            extent=count(runs,WARN if t<84 else HIT)
            error=None
            if new and t<108:
                assert extent,(facing,t,'outline hidden')
                lo=480-(114.4 if facing>0 else 176)
                hi=480+(176 if facing>0 else 114.4)
                error=round(max(abs(x-y)*width/960 for x,y in zip(extent,[lo,hi,360,480])),3)
                assert error<=2,(facing,t,error,extent)
            if new and t>=108:assert not extent
            if t in SAMPLES:
                im=rgba_foreground(runs,width)
                im.crop((245,300,720,498)).save(out/f'{gil.stem}-{facing}-{t}.png')
            records.append(dict(t=t,hp=actor.hp,boss=w.primary.hp,hips=[actor.x,actor.y],
                                hits=hits,missing=missing,extra=extra,width=width,rectangles=len(runs),fittedError=error))
        result[str(facing)]=records
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('before','after','out'):p.add_argument(name,type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    old=capture(a.before,a.out,False)
    new=capture(a.after,a.out,True)
    summary={}
    for k,rows in new.items():
        for l,r in zip(old[k],rows,strict=True):
            for item in ('t','hp','boss','hips','hits'):assert l[item]==r[item]
        active=[r['t'] for r in rows if r['hits']]
        assert active==list(range(84,108))
        summary[k]=dict(ticks=len(rows),active=active,hitTicks=[r['t'] for i,r in enumerate(rows) if i and r['hp']!=rows[i-1]['hp']],
                        maxInvisible=max(r['missing'] for r in rows),maxExtra=max(r['extra'] for r in rows),
                        worstFittedPx=max(r['fittedError'] or 0 for r in rows),maxRects=max(r['rectangles'] for r in rows),
                        minWidth=min(r['width'] for r in rows))
        board=Image.new('RGB',(950,217*5),'#202733')
        for i,t in enumerate((1,83,84,107,108)):
            for j,g in enumerate((a.before,a.after)):
                im=Image.open(a.out/f'{g.stem}-{k}-{t}.png')
                x=j*475;y=i*217
                board.paste(im,(x,y+16),im)
                ImageDraw.Draw(board).text((x+4,y),f'{g.stem}   t={t}   dir={k}',fill='white')
        board.save(a.out/f'spin-{k}.png')
    raw=json.dumps({'before':old,'after':new},separators=(',',':')).encode()
    (a.out/'ticks.json.gz').write_bytes(gzip.compress(raw,mtime=0))
    summary['traceSha256']=hashlib.sha256(raw).hexdigest()
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(summary)

if __name__=='__main__':main()
