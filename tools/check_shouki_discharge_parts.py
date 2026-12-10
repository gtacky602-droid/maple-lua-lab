"""Remove one sheet part at a time on a diagnostic copy and compare its final visible pixels."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import numpy as np
from audit_packed_roar import load_engine
from check_signora_ground_art import rgba_foreground
from test_shouki_compact_cast_budget import setup

def check(base,dest):
    with TemporaryDirectory() as folder:
        data={}
        widths={}
        for omit in (None,'arc','spark'):
            path=Path(folder)/'MapleLogic010.lua'
            s=(base/path.name).read_text(encoding='utf8')
            if omit:
                anchor="local rows=impactParts[name]"
                assert s.count(anchor)==1
                s=s.replace(anchor,"if name=='"+omit+"' then return end\n  "+anchor)
            path.write_text(s,encoding='utf8')
            lua,ctx=load_engine(base,path.parent)
            view=(base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
            lua.execute(view+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground;ctx.raster=raster\nend')(ctx)
            data[omit]={}
            for direction in (-1,1):
                s,w,spec=setup(ctx,lua,'WN02',480+direction*185)
                ctx.bindState(s)
                for t in range(1,174):
                    while w.cast.t<t:ctx.C.step(s,1/60,lua.table())
                    if t<168:continue
                    f=ctx.C.frame(s,'sprite','h64c32')
                    key=(direction,t)
                    if omit is None:
                        draw,width=ctx.fitForeground(f,5504)[:2];widths[key]=width
                    else:
                        width=widths[key];draw=ctx.raster(f,width,width*9//16)
                    im=rgba_foreground(draw,width)
                    data[omit][key]=np.asarray(im.crop((430,385,530,480)))
        results=[]
        for k,actual in data[None].items():
            counts={part:int(np.any(actual!=data[part][k],axis=2).sum()) for part in ('arc','spark')}
            assert min(counts.values())>0,(k,counts)
            results.append(dict(direction=k[0],tick=k[1],width=widths[k],worldPixelDifference=counts))
        dest.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':
    check(*map(Path,sys.argv[1:]))

