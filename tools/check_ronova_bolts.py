"""Compare swept collision inputs with the live Ronova painter in two unpacked GILs."""
import argparse
import json
import math
import sys
import subprocess
from unittest.mock import patch
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime import native,runtime
from experience import LEVELS
from test_weekly_composed_tiles import instrument,pixels

OUT = ROOT / 'evidence/boss-geometry/ronova-bolts'


def once(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


def load_stage(gil):
    retained = tempfile.TemporaryDirectory()
    overlay = Path(retained.name)
    readback = gil.parent / 'work' / gil.stem / 'work/readback'
    (overlay/'MapleView.lua').write_bytes((readback/'MapleView.lua').read_bytes())
    src = (readback/'MapleLogic013.lua').read_text('utf8')
    anchor = 'local function N(s,r,c)\nlocal h=r.spec.arena'
    src = once(src, anchor, anchor+'\nc.auditSegments={}')
    anchor = 'G.eachContact(s,r,p.seen,function(a,o)\nreturn(c.hits[o] or 0)<2'
    src = once(src, anchor, 'table.insert(c.auditSegments,{p.x,p.y,nx,ny,p.radius})\n'+anchor)
    anchor = "for _,p in ipairs(c.shots)do\nif p.kind=='wave'then"
    wrap = """c.auditDraw={}
do local draw=d
local function d(x,y,w,h,color,alpha,soft,angle)
 table.insert(c.auditDraw,{x,y,w,h,angle or 0})
 return draw(x,y,w,h,color,alpha,soft,angle)
end
"""
    src = once(src, anchor, wrap+anchor)
    anchor = 'v.areas={}\nfor _,z in ipairs(M.hazards(r,c))do'
    src = once(src, anchor, 'end\n'+anchor)
    (overlay/'MapleLogic013.lua').write_text(src,'utf8')
    ctx,vm,tmp=instrument(gil,overlay)
    probe=vm.execute((ROOT/'tools/probe_ronova_bolts.lua').read_text('utf8'))
    return ctx.C,probe,(ctx,vm,tmp,retained)


def load_web(baseline):
    read=Path.read_text
    def inject(p,*args,**kwargs):
        if p.parent!=ROOT or p.name not in ('stygian-ronova-view.lua','stygian-ronova-moves.lua'):
            return read(p,*args,**kwargs)
        src=subprocess.check_output(['git','show','e19a560412b1a04fc22ec48f1f133055c9d1a361:'+p.name],cwd=ROOT).decode() if baseline else read(p,*args,**kwargs)
        if p.name.endswith('moves.lua'):
            anchor='local function sampleShots(s,r,c)'
            src=once(src,anchor,anchor+'\n  c.auditSegments={}')
            anchor='G.eachContact(s,r,p.seen,function(a,key)'
            return once(src,anchor,'table.insert(c.auditSegments,{p.x,p.y,nx,ny,p.radius})\n     '+anchor)
        anchor="  for _,p in ipairs(c.shots) do"
        if anchor not in src: anchor="  for _,g in ipairs(c.waveFrame or {}) do"  # wave drawn from its hit box
        src=once(src,anchor,"  c.auditDraw={}\n  do local paint=rect\n  local function rect(x,y,w,h,col,alpha,soft,angle) table.insert(c.auditDraw,{x,y,w,h,angle or 0});return paint(x,y,w,h,col,alpha,soft,angle) end\n"+anchor)
        return once(src,'  v.areas={}','  end\n  v.areas={}')
    with patch.object(Path,'read_text',inject):
        vm,C=runtime()
    return C,vm.execute((ROOT/'tools/probe_ronova_bolts.lua').read_text('utf8')),(None,vm,None,None)


def masks(seg,rect):
    points=[]
    for x,y,nx,ny,r in seg:
        points.extend([(min(x,nx)-r,min(y,ny)-r),(max(x,nx)+r,max(y,ny)+r)])
    for x,y,w,h,angle in rect:
        co,si=math.cos(angle),math.sin(angle)
        points.extend((x+i*co-j*si,y+i*si+j*co) for i in (0,w) for j in (0,h))
    if not points:
        return np.zeros((1,1),bool),np.zeros((1,1),bool)
    px,py=zip(*points)
    y,x=np.mgrid[math.floor(min(py))-1:math.ceil(max(py))+1,math.floor(min(px))-1:math.ceil(max(px))+1]+.5
    hits=np.zeros(x.shape,bool);draw=hits.copy()
    for a,b,c,d,r in seg:
        dx,dy=c-a,d-b
        t=np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy),0,1) if dx or dy else 0
        hits|=(x-a-dx*t)**2+(y-b-dy*t)**2<=r*r
    for a,b,w,h,angle in rect:
        co,si=math.cos(angle),math.sin(angle)
        u,v=(x-a)*co+(y-b)*si,-(x-a)*si+(y-b)*co
        draw|=(u>=0)&(u<w)&(v>=0)&(v<h)
    return hits,draw


def run(args):
    envs=[load_web(b) for b in (True,False)] if args.web else [load_stage(p) for p in (args.before,args.after)]
    xp=LEVELS[199]['maple_reference_total_exp_to_reach']
    screens={};screen_stats={}
    def pair(key,side,reaction,lag,mode,geometry):
        rows=[]
        for i,(C,probe,(ctx,*_)) in enumerate(envs):
            def capture(frame):
                runs,width=ctx.fitForeground(frame,5504)
                name=f'{key}-{side}-R{518+i}'
                screens[name]=pixels(runs,width).resize((480,270),Image.Resampling.NEAREST)
                screen_stats[name]=dict(width=width,runs=len(runs))
                assert len(runs)<=5504
            rows.append(native(probe(C,xp,key,side,reaction,lag,mode,geometry,capture if geometry and ctx else None)))
        traces=[row.pop('trace') for row in rows]
        assert rows[0]==rows[1],(key,side,reaction,lag,rows)
        return rows[0],traces

    cases={};partial={};inputs=[];photos=[]
    for key in ('RN01','RN10','RN08'):
        for side in (-1,1):
            name=key+('-L' if side<0 else '-R')
            control,traces=pair(key,side,0,0,'idle',True)
            assert control['dir']==side,(name,control)
            summary=[]
            for i,trace in enumerate(traces):
                missing=extra=failed=active=blank=peak=0
                for t,segs,rects in trace:
                    assert segs==traces[0][t][1]
                    hits,draw=masks(segs,rects)
                    under=int((hits&~draw).sum());over=int((draw&~hits).sum())
                    if segs and side==1 and active==4:
                        rgb=np.full((*hits.shape,3),32,np.uint8)
                        rgb[hits&draw]=[230,230,227];rgb[hits&~draw]=[247,80,85];rgb[draw&~hits]=[35,180,235]
                        photos.append((f'{name} R{518+i} t{t}',Image.fromarray(rgb)))
                    missing+=under;extra+=over;failed+=bool(under or over)
                    active+=bool(segs);blank+=bool(segs and not rects);peak=max(peak,len(rects))
                summary.append(dict(ticks=len(trace),active=active,missingPixels=missing,extraPixels=extra,failedTicks=failed,hiddenActiveTicks=blank,peakRects=peak))
            assert summary[0]['failedTicks'] and not summary[1]['failedTicks'],(name,summary)
            data=dict(failedTicks=0,before=summary[0],after=summary[1],control=control)
            (partial if key=='RN08' else cases)[name]=data
            for reaction in (15,24):
                for lag in (0,15,30):
                    for mode in ('walk','jump','cross-dodge','cross-walk','hold-jump','aim-dodge'):
                        result,_=pair(key,side,reaction,lag,mode,False)
                        inputs.append(dict(case=name,reaction=reaction,latency=lag,policy=mode,**result))
    OUT.mkdir(exist_ok=True)
    (OUT/('web.json' if args.web else 'results.json')).write_text(json.dumps(dict(cases=cases,openingOnly=partial,inputs=inputs,foregroundSamples=screen_stats),indent=2)+'\n','utf8')
    if args.web:return
    image=Image.new('RGB',(440,3*100),'#202532');pen=ImageDraw.Draw(image)
    for i,(label,im) in enumerate(photos):
        x,y=(i%2)*220,(i//2)*100
        pen.text((x+5,y+3),label,fill='white')
        im.thumbnail((96,35));image.paste(im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST),(x+5,y+22))
    image.save(OUT/'projectile-overlay.png')
    sheet=Image.new('RGB',(960,6*292),'#202532');draw=ImageDraw.Draw(sheet)
    for i,(label,img) in enumerate(screens.items()):
        x,y=(i%2)*480,(i//2)*292
        draw.text((x+5,y+2),label,fill='white');sheet.paste(img,(x,y+22))
    sheet.save(OUT/'foreground.png')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--web',action='store_true')
    for name in ('before','after'):parser.add_argument('--'+name,type=Path)
    run(parser.parse_args())
