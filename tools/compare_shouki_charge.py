"""Compare the old full-lane ground cue and actual moving collision in WN12."""
import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from audit_shouki_remaining import ROOT
from test_shouki_compact_cast_budget import setup
from test_weekly_composed_tiles import instrument,pixels
from PIL import Image,ImageDraw


def collect(stage,feature):
    base=stage.parent/'work'/stage.stem/'work/readback'
    with TemporaryDirectory() as temp:
        shutil.copyfile(base/'MapleView.lua',Path(temp)/'MapleView.lua')
        ctx,lua,harness=instrument(stage,Path(temp))
        mod=ctx.modules['weekly-shouki']()(ctx.C)
        probe=lua.execute((ROOT/'tools/shouki_arm_wave_probe.lua').read_bytes())(mod,True,True)
        make=lua.execute((ROOT/'tools/measure_shouki_remaining.lua').read_bytes())
        rows={};panels=[];overlays=[]
        for direction in (-1,1):
            s,w,spec=setup(ctx,lua,'WN01',300)
            step=make(ctx.C,mod,probe,ctx,s,w,spec,'WN12','normal',direction,True)
            errors=[];measured=[]
            for t in range(1,133):
                hit,shown,_,_,_,runs,width,*_=step(t,t in (107,108,119,131))
                outlines=None
                if len(hit):
                    l,top,r,bottom=hit[1].values()
                    f=ctx.C.frame(s,'sprite','h64c32')
                    # The actual colored top edge of the single active WN12 shape.
                    if feature:
                        topbar=next(d for d in f.draws.values() if d.color=='#f8a9db')
                    else:
                        topbar=next(d for d in f.draws.values() if d.kind=='rect' and d.h==3 and d.opacity==.9)
                    delta=max(abs(topbar.x-l),abs(topbar.x+topbar.w-r))
                    measured.append([t,delta])
                    visualBottom=bottom if feature else f.weeklyBoss.warnings[1].y
                    outlines=([l,top,r,bottom],[topbar.x,topbar.y,topbar.x+topbar.w,visualBottom])
                if runs and direction<0:
                    im=pixels(runs,width).resize((320,180),Image.Resampling.NEAREST);panels.append(im)
                    im=im.copy()
                    if outlines:
                        pen=ImageDraw.Draw(im)
                        for box,color,stroke in zip(outlines,('cyan','magenta'),(3,1)):
                            pen.rectangle(tuple(n/3 for n in box),outline=color,width=stroke)
                    overlays.append(im)
            rows[str(direction)]=measured
        harness.cleanup()
        return rows,panels,overlays


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('old',type=Path);p.add_argument('new',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    board=Image.new('RGB',(1280,400));draw=ImageDraw.Draw(board);table={};comparison=board.copy();marks=ImageDraw.Draw(comparison)
    for row,(stage,feature) in enumerate(((a.old,False),(a.new,True))):
        table[stage.stem],images,marked=collect(stage.resolve(),feature)
        for i,img in enumerate(images):
            board.paste(img,(320*i,row*200+20));draw.text((320*i+3,row*200+2),f'{stage.stem} / WN12 / t={(107,108,119,131)[i]}')
            comparison.paste(marked[i],(320*i,row*200+20));marks.text((320*i+3,row*200+2),f'{stage.stem} / hit cyan / effect magenta')
    comparison.save(a.out/'charge-overlay.png')
    board.save(a.out/'charge-compare.png')
    (a.out/'charge-compare.json').write_text(json.dumps(table,separators=(',',':'))+'\n',encoding='utf8')
