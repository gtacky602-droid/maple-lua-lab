"""Measure WN02 at the actual point predicate, draw commands and final foreground."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile

from PIL import Image,ImageDraw
from runtime import ROOT,runtime
from test_shouki_compact_cast_budget import setup
from test_weekly_composed_tiles import instrument,pixels


def extent(rects):
    return [min(r[0] for r in rects),min(r[1] for r in rects),
            max(r[0]+r[2] for r in rects),max(r[1]+r[3] for r in rects)] if rects else None


def run(gil,overlay,output,baseline):
    output.mkdir(parents=True,exist_ok=True)
    folder=tempfile.TemporaryDirectory()
    if gil:
        rb=gil.parent/'work'/gil.stem/'work/readback'
        shutil.copyfile(rb/'MapleView.lua',Path(folder.name)/'MapleView.lua')
        if overlay: shutil.copyfile(overlay/'MapleLogic010.lua',Path(folder.name)/'MapleLogic010.lua')
        ctx,lua,harness=instrument(gil,Path(folder.name))
        C=ctx.C
        factory=ctx.modules['weekly-shouki']()
    else:
        lua,C=runtime()
        ctx=type('Context',(),{'C':C})()
        factory=lua.execute((ROOT/'weekly-shouki.lua').read_bytes())
    controller=factory(C)
    advance=lua.execute((ROOT/'tools/shouki_arm_wave_probe.lua').read_bytes())(controller,bool(gil))
    readRim=lua.eval("""function(r)
      local l,t,h,b=10000,10000,-10000,-10000
      for _,v in ipairs(r) do if v[5]=='#e4a8ff' then
       l=math.min(l,v[1]);t=math.min(t,v[2]);h=math.max(h,v[1]+v[3]);b=math.max(b,v[2]+v[4])
      end end
      if h>l then return l,t,h,b end
    end""")
    board=Image.new('RGB',(1280,392))
    pen=ImageDraw.Draw(board)
    cases={}
    for direction,x in [('L',240),('R',720)]:
        for variant,arms in [('normal',()),('left',('left',)),('right',('right',)),('both',('left','right')),('restart',('left',))]:
            s,w,spec=setup(ctx,lua,'WN02',x)
            for arm in arms:w.suppressed[arm]=(w.clock+75 if variant=='restart' else 10000)
            row=dict(ticks=0,hits=[],failedTicks=[],samples=[],firstWarning={},maximumRects=0,minWidth=640,maxFinalError=0)
            for tick in range(1,264):
                s.t=tick/60
                oracle=advance(s,w,spec)
                assert w.cast.t==tick
                hit=[oracle[i] for i in range(1,5)] if oracle else None
                frame=C.frame(s,'sprite','h64c32')
                warnings=frame.weeklyBoss.warnings
                legacy=[]
                for i in range(1,len(warnings)+1):
                    hint=warnings[i]
                    row['firstWarning'].setdefault(str(hint.starts),tick)
                    if hint.starts<=tick:
                        legacy.append([hint.lo,hint.y-hint.h,hint.hi-hint.lo,hint.h])
                rects=[]
                top_edges=[]
                for i in range(1,len(frame.draws)+1):
                    draw=frame.draws[i]
                    if baseline and draw.kind=='rect' and draw.h==3 and draw.w==88 and draw.opacity==.9:
                        top_edges.append((draw.x,draw.y,draw.color))
                    if draw.kind=='rect' and draw.color=='#e4a8ff':
                        rects.append([draw.x+s.camera,draw.y,draw.w,draw.h])
                if baseline:
                    rects=[]
                    for left,top,color in top_edges:
                        edges=[]
                        for j in range(1,len(frame.draws)+1):
                            d=frame.draws[j]
                            if d.kind!='rect' or d.color!=color:continue
                            if ((d.x in (left,left+85) and d.y==top and d.w==3 and d.opacity==.46)
                                or (d.x==left and d.w==88 and (d.y==top or d.h==4) and top<=d.y<=top+106)):
                                edges.append([d.x+s.camera,d.y,d.w,d.h])
                        assert len(edges)>=4, (direction,variant,tick,edges)
                        rects.extend(edges)
                    assert extent(rects)==extent(legacy),(direction,variant,tick)
                visual=extent(rects)
                if hit:row['hits'].append(tick)
                if hit!=visual:row['failedTicks'].append(tick)
                row['ticks']+=1
                if hit or visual:row['samples'].append([tick,hit,visual])
                if gil:
                    runs,width=ctx.fitForeground(frame,5504)
                    row['minWidth']=min(row['minWidth'],width)
                    row['maximumRects']=max(row['maximumRects'],len(runs))
                    if not baseline:
                        actual=readRim(runs)
                        assert bool(hit)==bool(actual),(direction,variant,tick,actual,hit)
                        if hit:
                            err=max(abs(a-b)*width/960 for a,b in zip(actual,hit))
                            row['maxFinalError']=max(row['maxFinalError'],err)
                            assert err<=2,(direction,variant,tick,hit,actual)
                    if direction=='L' and variant in ('normal','both') and tick in (36,72,120,168):
                        col=(36,72,120,168).index(tick)*320;top=int(variant=='both')*196
                        pic=pixels(runs,width).resize((320,180),Image.Resampling.NEAREST)
                        board.paste(pic,(col,top+16));pen.text((col+4,top+1),f'{variant} t={tick} {width}px')
            if not baseline: assert not row['failedTicks']
            if not gil:
                row.pop('maximumRects');row.pop('minWidth');row.pop('maxFinalError')
            cases[f'WN02-{variant}-{direction}']=row
    if gil:board.save(output/'foreground.png');harness.cleanup()
    result={'stage':gil.stem if gil else 'Web','original':baseline,'cases':cases}
    (output/'results.json').write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
    folder.cleanup()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--stage',type=Path)
    p.add_argument('--overlay',type=Path);p.add_argument('--baseline',action='store_true')
    a=p.parse_args();run(a.stage and a.stage.resolve(),a.overlay,a.out,a.baseline)
