"""Compare authoritative hazard rows, both HP pools and mark bounds on every frame."""
import argparse, gzip, json, shutil, tempfile
from pathlib import Path
from render_rerir_order18 import ROOT, SETUP
from experience import LEVELS
from test_weekly_composed_tiles import instrument
from runtime import native

def check(stage, overlay, webBase=False):
    xp=LEVELS[192]["maple_reference_total_exp_to_reach"]
    raw=SETUP.replace("a.x,a.y,a.inv=480+dir*180,480,500","a.x,a.y,a.inv=480+dir*offset,480,0").replace("function(ctx,k,dir,exp)","function(ctx,k,dir,exp,offset)").replace("return f,r.boss.x-s.camera,r.boss.y,c.dir", """
    local marks={}
    for _,d in ipairs(f.draws) do
     if d.color=='#ffa7ba' or d.color=='#bb475b' then
      local z=f.endgameRun.areas[1]
      assert(z and d.x+s.camera>=z.left-1 and d.x+d.w+s.camera<=z.right+1 and d.y>=z.top and d.y+d.h<=z.bottom)
      marks[#marks+1]={d.x+s.camera,d.y,d.w,d.h,d.color}
     end
    end
    return {hp=a.hp,ally=s.actors[2].hp,bossHP=r.boss.hp,x=r.boss.x,dir=c.dir,areas=f.endgameRun.areas,mark=marks}
    """)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        if stage:
            shutil.copy(stage.parent/"work"/stage.stem/"work/readback/MapleView.lua",folder)
        if overlay:shutil.copy(overlay/"MapleLogic013.lua",folder)
        if stage:
            ctx,lua,host=instrument(stage,folder)
        else:
            from runtime import runtime
            from unittest.mock import patch
            import subprocess
            from contextlib import nullcontext
            original=Path.read_text
            web=ROOT/'stygian-rerir-view.lua'
            source=subprocess.check_output(['git','show','bab83e76:stygian-rerir-view.lua'],cwd=ROOT).decode()
            with (patch.object(Path,'read_text',lambda p,*a,**k:source if p==web else original(p,*a,**k)) if webBase else nullcontext()):
                lua,C=runtime()
            ctx=lua.table();ctx.C=C;ctx.modules=lua.table()
            for name in ('stygian-geometry','stygian-rerir-moves'):
                ctx.modules[name]=lua.eval('function(m) return function() return m end end')(lua.execute((ROOT/(name+'.lua')).read_bytes()))

        output={}
        for key,duration in (("RR01",270),("RR02",180)):
            for sign in (-1,1):
                for offset in (60,180):
                    get=lua.eval(raw)(ctx,key,sign,xp,offset)
                    output[f"{key}/{sign}/{offset}"]=[native(get(t)) for t in range(duration)]
        return output
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--before',type=Path);ap.add_argument('--after',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--overlay',type=Path);a=ap.parse_args()
    assert bool(a.before)==bool(a.after)
    base=check(a.before,None,True);after=check(a.after,a.overlay);summary={}
    for key,rows in after.items():
        hp=[];parts=set()
        for i,(x,y) in enumerate(zip(base[key],rows,strict=True)):
            old=x.pop("mark");assert not old and {k:v for k,v in y.items() if k!="mark"}==x,(key,i)
            parts.add(len(y['mark']))
            if not hp or hp[-1][1]!=y["hp"]:hp.append([i,y["hp"]])
        summary[key]=dict(frames=len(rows),hp=hp,markRectangleCounts=sorted(parts))
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/'all-frames.json.gz').write_bytes(gzip.compress(json.dumps(after,separators=(',',':')).encode(),mtime=0))
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
