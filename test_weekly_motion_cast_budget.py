"""Measure one entire cast through the readback compositor, including recovery."""
import argparse
import json
from pathlib import Path
from test_weekly_composed_tiles import instrument,setup_boss

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('gil',type=Path);p.add_argument('staged',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();out={'columns':['tick','fitWidth','fitted','full640','hp','bossHP','tiles']}
    for boss,move,end in [('andrius','WA10',252),('dvalin','WD03',324)]:
        ctx,lua,files=instrument(a.gil.resolve(),a.staged.resolve())
        C=ctx.C;s,w=setup_boss(C,lua,boss,move)
        count=lua.eval('function(C,f) local n=0;for _,d in ipairs(f.draws) do if C.nativeWeeklyPoseTiles[d] then n=n+1 end end;return n end')
        frames=[];empty=lua.table()
        for t in range(1,end):
            C.step(s,1/60,empty)
            assert w.cast.tick==t
            f=C.frame(s,'sprite','h64c32');actual,width=ctx.fitForeground(f,5504)
            n=len(actual)
            fixed=n if width==640 else len(ctx.raster(f,640,360))
            frames.append([t,width,n,fixed,s.actors[1].hp,w.primary.hp,count(C,f)])
        out[move]={'frames':frames,'max640':max(frames,key=lambda r:r[3]),'minWidth':min(r[1] for r in frames)}
        print(move,out[move]['max640'],out[move]['minWidth'],flush=True)
    a.output.write_text(json.dumps(out,separators=(',',':'))+'\n',encoding='utf8')
