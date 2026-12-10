"""Compare the complete danger outline against the final fitted foreground, including all four corners."""
import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image,ImageDraw
from audit_boss_geometry import ROOT
from experience import LEVELS
from test_weekly_composed_tiles import instrument,pixels

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",type=Path);p.add_argument("out",type=Path);p.add_argument("--overlay",type=Path);p.add_argument("--original",action="store_true")
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    base=args.stage.parent/"work"/args.stage.stem/"work/readback"
    with TemporaryDirectory() as temp:
        shutil.copyfile(base/"MapleView.lua",Path(temp)/"MapleView.lua")
        if args.overlay:shutil.copyfile(args.overlay/"MapleLogic013.lua",Path(temp)/"MapleLogic013.lua")
        ctx,lua,keep=instrument(args.stage,Path(temp))
        make=lua.execute((ROOT/"tools/audit_rerir_burst.lua").read_bytes())
        fit=lua.eval("""function(ctx,success,old,snap)
         local rows={}
         return function(t,f,out)
          local runs,width=ctx.fitForeground(f,5504)
          local col=t==1008 and '#ff769f' or '#d8597b'
          local count=0
          local top,bottom,left,right={},{},{},{}
          local x0=math.floor(40*width/960+.5);local x1=math.floor(920*width/960+.5)
          local floor=math.floor(480*width/960+.5)
          local minX,minY,maxX,maxY=10000,10000,-1,-1
          for _,r in ipairs(runs) do
           if r[5]==col or r[5]=='#d8597b' or r[5]=='#ff769f' then
            assert(r[5]==col,'Unexpected terminal attack color')
            local l=math.floor(r[1]*width/960+.5);local h=math.floor((r[1]+r[3])*width/960+.5)
            local u=math.floor(r[2]*width/960+.5);local b=math.floor((r[2]+r[4])*width/960+.5)
            minX,minY,maxX,maxY=math.min(l,minX),math.min(u,minY),math.max(h,maxX),math.max(b,maxY)
            count=count+1
            if u<=0 and b>0 then for x=l,h-1 do top[x]=true end end
            if u<floor and b>=floor then for x=l,h-1 do bottom[x]=true end end
            if l<=x0 and h>x0 then for y=u,b-1 do left[y]=true end end
            if l<x1 and h>=x1 then for y=u,b-1 do right[y]=true end end
           end
          end
          local missing=0
          if not success and t>=960 and t<=1008 then
           for x=x0,x1-1 do if not top[x] then missing=missing+1 end;if not bottom[x] then missing=missing+1 end end
           for y=0,floor-1 do if not left[y] then missing=missing+1 end;if not right[y] then missing=missing+1 end end
          end
          local extent=count>0 and math.max(math.abs(minX-x0),math.abs(minY),math.abs(maxX-x1),math.abs(maxY-floor)) or 0
          rows[#rows+1]={t,width,#runs,count,missing,extent}
          if t==960 or t==1008 or t==1009 then snap(t,runs,width) end
         end,rows end""")
        canvas=Image.new("RGB",(960,816),"#1f242e");draw=ImageDraw.Draw(canvas)
        allrows={}
        for idx,(key,target,side) in enumerate((key,target,side) for key in ("RR09","RR13") for target in (0,3) for side in (-1,1)):
            def snap(t,runs,width):
                if side!=-1:return
                col={960:0,1008:1,1009:2}[t];row=idx//2
                canvas.paste(pixels(runs,width).resize((320,180),Image.Resampling.NEAREST),(320*col,204*row+20))
                draw.text((320*col+4,204*row+4),f"{key} lights {target} t={t}",fill="white")
            listener,rows=fit(ctx,target==3,args.original,snap)
            make(ctx.C,LEVELS[192]["maple_reference_total_exp_to_reach"],key,side,target,24,30,False)(listener,1020)
            vals=[list(row.values()) for row in rows.values()]
            assert len(vals)==62
            if not args.original:
                for t,width,runs,count,missing,extent in vals:
                    assert bool(count)==(target<3 and 960<=t<=1008) and not missing and extent<=1,(key,target,side,t,width,count,missing,extent)
            allrows[f"{key}-{side}-{target}"]=vals
        canvas.save(args.out/"burst-frames.png")
        (args.out/"foreground.json").write_text(json.dumps(allrows,separators=(",",":"))+"\n",encoding="utf8")
if __name__=="__main__":main()
