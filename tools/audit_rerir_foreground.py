"""Measure Rerir's spike volleys through the packed final foreground compositor."""
import argparse
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from scipy.ndimage import distance_transform_edt
from audit_boss_geometry import ROOT
from experience import LEVELS
from test_weekly_composed_tiles import instrument

SETUP="""function(ctx,maker,key,variant,side,exp)
 local C=ctx.C
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,exp,'quest')
 C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
 C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:extreme:troupe')
 local r=s.endgameRun;local a=s.actors[1]
 r.boss.x=480;a.x=480+80*side
 s.actors[2].hp=0;a.inv=500
 r.stage=key=='RR03' and 1 or 2;r.phase='cast'
 local c=maker(C,ctx.modules['stygian-geometry']()).begin(s,r,key,variant);r.cast=c
 return function()
  C.step(s,1/60,{})
  if r.cast~=c or c.t>=c.data.recovery[1] then return end
  if #c.shots==0 then return c.t end
  local f=C.frame(s,'sprite','h64c32')
  local runs,width=ctx.fitForeground(f,5504)
  local foreground={}
  for _,v in ipairs(runs) do
   if v[5]=='#e687a7' or v[5]=='#fff0ce' then foreground[#foreground+1]={v[1],v[2],v[3],v[4]} end
  end
  local shots={}
  for _,p in ipairs(c.shots) do shots[#shots+1]={p.x-p.dx,p.y-p.dy,p.x,p.y,p.radius} end
  return c.t,width,#runs,shots,foreground
 end
end"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",type=Path);p.add_argument("out",type=Path);args=p.parse_args()
    readback=args.stage.parent/"work"/args.stage.stem/"work/readback"
    with TemporaryDirectory() as folder:
        shutil.copyfile(readback/"MapleView.lua",Path(folder)/"MapleView.lua")
        ctx,lua,keep=instrument(args.stage,Path(folder))
        make=lua.eval(SETUP);rows={}
        for key,variant in [("RR03",None),("RR08","B")]:
            for side in [-1,1]:
                step=make(ctx,ctx.modules["stygian-rerir-moves"](),key,variant,side,LEVELS[192]["maple_reference_total_exp_to_reach"])
                case=[]
                while True:
                    sample=step()
                    if sample is None:break
                    if isinstance(sample,int):continue
                    t,width,count,shots,runs=sample
                    scale=width/960
                    height=round(540*scale)
                    hit=np.zeros((height,width),bool);ink=hit.copy()
                    for s in shots.values():
                        x,y,nx,ny,r=[s[i]*scale for i in range(1,6)]
                        l=max(0,int(min(x,nx)-r)-1);right=min(width,int(max(x,nx)+r)+2)
                        top=max(0,int(min(y,ny)-r)-1);bottom=min(height,int(max(y,ny)+r)+2)
                        if l>=right or top>=bottom:continue
                        yy,xx=np.ogrid[top+.5:bottom+.5,l+.5:right+.5]
                        dx,dy=nx-x,ny-y
                        u=np.clip(((xx-x)*dx+(yy-y)*dy)/(dx*dx+dy*dy or 1),0,1)
                        hit[top:bottom,l:right] |= (xx-x-u*dx)**2+(yy-y-u*dy)**2<=r*r
                    for v in runs.values():
                        x,y,w,h=[v[i]*scale for i in range(1,5)]
                        l,top,right,bottom=map(round,(x,y,x+w,y+h))
                        ink[max(0,top):bottom,max(0,l):right]=True
                    distances=[]
                    for a,b in [(hit,ink),(ink,hit)]:
                        diff=a&~b
                        distances.append(round(float(distance_transform_edt(~b)[diff].max()),3) if diff.any() and b.any() else None if diff.any() else 0)
                    case.append([t,width,count,*distances])
                rows[key+("-B" if variant else "")+("-L" if side<0 else "-R")]=case
    args.out.write_text(json.dumps(rows,separators=(",",":"))+"\n",encoding="utf8")
if __name__=="__main__":main()
