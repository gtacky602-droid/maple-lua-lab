"""Verify early brackets survive the shipped foreground compositor until the original lock."""
import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from test_weekly_composed_tiles import instrument, setup_boss, pixels

def check(gil, output, overlay=None):
    readback=gil.parent/'work'/gil.stem/'work/readback'
    output.mkdir(parents=True,exist_ok=True)
    rows=[]
    board=Image.new('RGB',(960,4*196))
    label=ImageDraw.Draw(board)
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        shutil.copyfile(readback/'MapleView.lua',p/'MapleView.lua')
        if overlay: shutil.copyfile(overlay/'MapleLogic009.lua',p/'MapleLogic009.lua')
        ctx,lua,harness=instrument(gil,p)
        visible=lua.eval("""function(r)
          local n,l,h=0,10000,-10000
          for _,a in ipairs(r) do if a[5]=='#82e7b4' then
           n=n+1;l=math.min(l,a[1]);h=math.max(h,a[1]+a[3])
          end end
          return n,l,h
        end""")
        try:
            for line, start in enumerate((243,436,524,627.2)):
                s,w=setup_boss(ctx.C,lua,'dvalin','WD03');s.actors[1].x=start
                landed=None; earlyBounds=None;worst=0
                for t in range(1,324):
                    ctx.C.step(s,1/60,lua.table())
                    frame=ctx.C.frame(s,'sprite','h64c32')
                    runs,width=ctx.fitForeground(frame,5504)
                    assert width==640
                    n,l,h=visible(runs)
                    assert (n>0)==(t<48),(start,t,n)
                    if t<48:
                        earlyBounds=(l,h)
                    if t==48:
                        c=w.cast
                        landed=c.right if c.dir<0 else c.left
                        assert max(abs(earlyBounds[0]-landed+38),abs(earlyBounds[1]-landed-38))*width/960<=1
                    worst=max(worst,len(runs))
                    if t in (1,48,90):
                        x=(1,48,90).index(t)*320;y=line*196
                        board.paste(pixels(runs,width).resize((320,180),Image.Resampling.NEAREST),(x,y+16))
                        label.text((x+3,y+1),f'x={start} t={t}  {len(runs)} rects')
                rows.append(dict(x=start,earlyBounds=earlyBounds,lockedCenter=landed,maxRects=worst,
                                 finalHP=s.actors[1].hp,preLockVisible=47,width=640))
        finally: harness.cleanup()
    board.save(output/'forecast.png')
    (output/'forecast.json').write_text(json.dumps(dict(rows=rows,gilSha256=hashlib.sha256(gil.read_bytes()).hexdigest()),indent=2)+'\n',encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--overlay',type=Path)
    a=p.parse_args();check(a.stage.resolve(),a.output,a.overlay)
