"""Check the first visible cast frame for each independently suppressed R481 arm."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
from test_shouki_compact_cast_budget import setup
from test_weekly_composed_tiles import instrument,pixels

def verify(gil,folder,output):
    stage=gil.parent/'work'/gil.stem/'work/readback'
    results=[]
    with TemporaryDirectory() as temp:
        td=Path(temp)
        copyfile(stage/'MapleView.lua',td/'MapleView.lua')
        if folder:copyfile(folder/'MapleLogic010.lua',td/'MapleLogic010.lua')
        ctx,lua,harness=instrument(gil,td)
        try:
            for x in (240,720):
                for left,right in ((0,0),(10000,0),(0,10000),(10000,10000),(75,0)):
                    s,w,spec=setup(ctx,lua,'WN02',x)
                    w.suppressed.left=w.clock+left;w.suppressed.right=w.clock+right
                    assert w.cast.t==0
                    f=ctx.C.frame(s,'sprite','h64c32')
                    runs,width=ctx.fitForeground(f,5504)
                    im=pixels(runs,width)
                    row={}
                    for target,start,suppressed in [(240,72,left),(720,120,right),(480,168,0)]:
                        lo=round((target-44)*width/960);hi=round((target+44)*width/960)
                        crop=im.crop((lo-1,0,hi+2,im.height))
                        count=sum(n for n,rgb in crop.getcolors(crop.width*crop.height) if rgb==(173,139,206))
                        actual=[f.weeklyBoss.warnings[i].starts for i in range(1,len(f.weeklyBoss.warnings)+1)
                                if f.weeklyBoss.warnings[i].lo==target-44]
                        expected=[max(start,suppressed)] if suppressed<start+6 else []
                        assert actual==expected and bool(count)==bool(expected),(x,target,count,actual,expected)
                        row[target]=dict(hintStart=actual[0] if actual else None,visiblePixelsAtTickZero=count)
                    results.append(dict(x=x,left=left,right=right,targets=row))
        finally:harness.cleanup()
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('out',type=Path);p.add_argument('--overlay',type=Path)
    a=p.parse_args();verify(a.stage.resolve(),a.overlay,a.out)
