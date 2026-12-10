"""Capture the final packed compositor at the first floor cue, facing lock and initial impact."""
import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image,ImageDraw
import numpy as np
from audit_boss_geometry import ROOT
from experience import LEVELS
from test_weekly_composed_tiles import instrument,pixels

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--overlay",type=Path);args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    base=args.stage.parent/"work"/args.stage.stem/"work/readback"
    canvas=Image.new("RGB",(960,3*204),"#1d2028");pen=ImageDraw.Draw(canvas)
    results={}
    with TemporaryDirectory() as temp:
        shutil.copyfile(base/"MapleView.lua",Path(temp)/"MapleView.lua")
        if args.overlay:shutil.copyfile(args.overlay/"MapleLogic013.lua",Path(temp)/"MapleLogic013.lua")
        ctx,lua,host=instrument(args.stage,Path(temp))
        setup=lua.eval("""function(ctx,key,exp)
          local C=ctx.C;local s=C.new(12)
          C.action(s,'story_start');C.grantExp(s,exp,'quest')
          C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
          C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:extreme:troupe')
          local r=s.endgameRun;local a=s.actors[1]
          s.actors[2].hp=0;a.x,a.y,a.inv=400,480,500;r.boss.x=480
          r.phase='cast';r.stage=key=='RR01' and 1 or 2
          local M=ctx.modules['stygian-rerir-moves']()(C,ctx.modules['stygian-geometry']())
          local c=M.begin(s,r,key);r.cast=c
          return function(t)
            while c.t<t do C.step(s,1/60,{}) end
            local f=C.frame(s,'sprite','h64c32')
            local runs,width=ctx.fitForeground(f,5504)
            -- Count only fitted foreground that survived the raster. Shades are the
            -- solid crimson edges and pink contact edges emitted by the live view.
            local area=0
            for _,d in ipairs(runs) do
              if d[5]=='#be4468' or d[5]=='#ff98bd' then area=area+d[3]*d[4] end
            end
            local clean={}
            for k,v in pairs(f) do clean[k]=v end
            clean.draws={}
            for _,d in ipairs(f.draws) do
              if d.color~='#be4468' and d.color~='#ff98bd' then clean.draws[#clean.draws+1]=d end
            end
            local reference=ctx.raster(clean,width,width*9//16)
            return runs,width,area,reference
          end,c.data.lock_ticks[1],c.windows[1].first
        end""")
        for i,(key,cue) in enumerate([("RR01",0),("RR06",0),("RR10",60 if args.overlay or "R490" in args.stage.stem else 108)]):
            render,lock,impact=setup(ctx,key,LEVELS[192]["maple_reference_total_exp_to_reach"])
            results[key]={}
            for j,(label,t) in enumerate([("cue",cue),("lock",lock),("impact",impact)]):
                runs,width,ink,reference=render(t)
                img=pixels(runs,width)
                canvas.paste(img.resize((320,180),Image.Resampling.NEAREST),(320*j,204*i+20))
                pen.text((320*j+4,204*i+3),f"{key} {label} t={t} w={width}",fill="white")
                region=tuple(round(c*width/960) for c in (385,398,416,479))
                ref=np.asarray(pixels(reference,width).crop(region))
                actual=np.asarray(img.crop(region))
                actor=(ref!=0).any(axis=2)
                retained=((ref==actual).all(axis=2)&actor).sum()
                results[key][label]=[t,width,len(runs),round(ink,2),int(actor.sum()),int(retained)]
    canvas.save(args.out/"warning-frames.png")
    (args.out/"foreground.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")
if __name__=="__main__":main()
