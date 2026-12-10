"""Run all five armored move timelines through the final readback compositor."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from test_weekly_composed_tiles import instrument
from test_raiden_giant_arm_motion import setup_cast

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('staged',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    summary={}
    for key in ('WR10','WR11','WR11.sweep','WR13','WR15'):
        ctx,lua,tmp=instrument(a.gil.resolve(),a.staged.resolve())
        C=ctx.C;s,w,spec,c,actor=setup_cast(lua,C,key);empty=lua.table()
        worst={'count':0};width_min=640;hp=[];trace=sha256()
        for t in range(1,int(c.move.total)):
            while c.t<t:C.step(s,1/60,empty)
            assert w.cast and w.cast.t==t
            f=C.frame(s,'sprite','h64c32')
            runs,width=ctx.fitForeground(f,5504);width_min=min(width_min,width)
            n=len(runs) if width==640 else len(ctx.raster(f,640,360))
            if n>worst['count']:worst={'tick':t,'count':n,'headroom':5504-n}
            if not hp or hp[-1][1]!=actor.hp:hp.append([t,actor.hp])
            trace.update(str((t,n,width,actor.hp,w.primary.hp)).encode())
        summary[key]={'frames':t,'minWidth':width_min,'worst640':worst,'hp':hp,'traceSha256':trace.hexdigest()}
        print(key,t,width_min,worst,flush=True)
    summary['baselineGilSha256']=sha256(a.gil.read_bytes()).hexdigest()
    a.out.write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
