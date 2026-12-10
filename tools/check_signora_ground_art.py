"""Compare the final foreground, inputs and HP for both of Signora's ground effects."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw
import numpy as np
from audit_native_signora import TRACE

from runtime import native

# The existing native battle replay also compares the actual damage geometry and projectiles.
# Observe the same state before it advances to the next tick, without changing the game.
CAPTURE = """
function(ctx,key,side,save,full)
 local rows={}
 local windInk={['#542136']=true,['#8d3241']=true,['#c53e3b']=true,['#ed6142']=true,['#fc9f4b']=true,['#ffd56d']=true}
 local samples=key=='WS07' and {[90]=true,[102]=true,[150]=true,[210]=true} or
  {[82]=true,[120]=true,[128]=true,[239]=true,[240]=true,[248]=true}
 return function(t,s,c)
  local f=ctx.C.frame(s,'sprite','h64c32')
  local ice=0;local route=0;local rim=0;local smoke=0
  local minX,maxX=9999,-9999
  for _,d in ipairs(f.draws) do
   local ink=d.color
   if d.kind=='rect' and (ink=='#3377a7' or ink=='#83bddd' or ink=='#c6f5ff' or ink=='#b3dbed') then
    ice=ice+1
    if key=='WS07' then
     local half=t<108 and 29 or 66
     assert(d.x+s.camera>=c.points[1].x-half and d.x+s.camera+d.w<=c.points[1].x+half)
     assert(d.y>=c.points[1].y-135 and d.y+d.h<=c.points[1].y)
    end
   elseif d.kind=='rect' and ink=='#d78b62' then
    if d.w==16 then smoke=smoke+1 else route=route+1 end
   elseif d.kind=='rect' and ink=='#edba85' then route=route+1
   elseif d.kind=='rect' and windInk[ink] then
    rim=rim+1;minX=math.min(minX,d.x+s.camera);maxX=math.max(maxX,d.x+s.camera+d.w)
    assert(c.twister and math.abs(d.x+s.camera-c.twister)<=45 and d.x+s.camera+d.w<=c.twister+45)
    assert(d.y>=c.floor-111 and d.y+d.h<=c.floor)
   end
  end
  local width,count,wide,area,maxPanel,visible,icePixels
  if full or samples[t] then
   local draw; draw,width=ctx.fitForeground(f,5504);count=#draw
   -- Use the locked world coordinate; the same crop is used on the two versions.
   local x=key=='WS07' and c.points[1].x or (c.twister or (c.tornadoStart+c.tornadoEnd)/2)
   wide,area,maxPanel,visible,icePixels=0,0,0,{},0
   for _,run in ipairs(draw) do
    local rgb=string.sub(run[5],1,7)
    if key=='WS14' and c.twister and windInk[rgb] then
     local x0,x1=math.max(run[1],c.twister-s.camera-45),math.min(run[1]+run[3],c.twister-s.camera+45)
     local y0,y1=math.max(run[2],c.floor-111),math.min(run[2]+run[4],c.floor)
     local pixels=math.max(0,x1-x0)*math.max(0,y1-y0)*(width/960)^2
     if pixels>0 then visible[rgb]=(visible[rgb] or 0)+pixels end
    elseif key=='WS07' and (rgb=='#3377a7' or rgb=='#83bddd' or rgb=='#c6f5ff' or rgb=='#b3dbed') then
     icePixels=icePixels+run[3]*run[4]*(width/960)^2
    end
    if rgb=='#ffe3a8' or rgb=='#ff875c' then
     if run[3]>24 and run[4]>8 then wide=wide+1 end
     area=area+run[3]*run[4]
     maxPanel=math.max(maxPanel,run[3]*run[4])
    end
   end
   if samples[t] then save(t,x-s.camera,draw,width) end
  end
  rows[#rows+1]={tick=t,ice=ice,route=route,rim=rim,smoke=smoke,width=width,count=count,wide=wide,area=area,maxPanel=maxPanel,visible=visible,icePixels=icePixels}
 end,rows
end
"""

def rgba_foreground(runs,width):
    # MapleView.place uses Color.FromRGBA for nine-character colors. The compositor has
    # already blended signoraTint against any previously drawn foreground pixels.
    height=width*9//16
    rgba=np.zeros((height,width,4),dtype=np.uint8)
    for run in runs.values():
        x,y,w,h,shade=(run[i] for i in range(1,6))
        value=bytes.fromhex(shade[1:])
        color=tuple(value) if len(value)==4 else (*value,255)
        x0,x1=round(x*width/960),round((x+w)*width/960)
        y0,y1=round(y*height/540),round((y+h)*height/540)
        rgba[max(0,y0):min(height,y1),max(0,x0):min(width,x1)]=color
    return Image.fromarray(rgba).resize((960,540),Image.Resampling.NEAREST)

def collect(base, overlay, move, side, full):
    from audit_packed_roar import load_engine
    engine,ctx=load_engine(base,overlay)
    view=(overlay/"MapleView.lua")
    view=(view if view.is_file() else base/"MapleView.lua").read_text(encoding="utf8")
    prefix='local workshop,workshopIndex=nil,1'
    assert view.count(prefix)==1
    engine.execute(view.split(prefix)[0]+"ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground;ctx.raster=raster\nend")(ctx)
    spec=next(s for s in ctx.refs[547].values() if s.controller=="signora")
    run=engine.eval(TRACE.replace("side,walk,stride)","side,walk,stride,observe)").replace(
        "  local row={t,a.hp,a.x,a.y}","  observe(t,s,c)\n  local row={t,a.hp,a.x,a.y}"))
    frames={}
    def save(t,x,runs,width):
        span=108 if move=="WS07" else 220
        crop=rgba_foreground(runs,width).crop((round(x)-span,348,round(x)+span,487))
        backdrop=Image.new("RGBA",crop.size,"#29243b")
        backdrop.alpha_composite(crop)
        frames[t]=backdrop.convert("RGB")
    sample,rows=engine.eval(CAPTURE)(ctx,move,side,save,full)
    events,_=run(ctx,spec,move,side,False,0,sample)
    return native(events),native(rows),frames

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--only",choices=["WS07","WS14"],nargs="+",default=["WS07","WS14"])
    parser.add_argument("--full-foreground",action="store_true")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    report={}
    for key in args.only:
        images=[]
        for side in (-1,1):
            old,old_rows,old_images=collect(args.base,args.base,key,side,args.full_foreground)
            new,rows,new_images=collect(args.base,args.candidate,key,side,args.full_foreground)
            assert old==new
            for row in rows:
                t=row["tick"]
                if key=="WS07":
                    assert (row["ice"]>0)==(t<108 or 150<=t<222)
                else:
                    assert (row["rim"]>0)==(120<=t<144 or 240<=t<264)
                    assert (row["route"]==7)==(t<120 or 144<=t<240)
            if args.full_foreground:
                assert all(r["wide"]==0 and r["count"]<=5504 for r in rows)
                assert any(r["wide"]>0 for r in old_rows)
                if key=="WS07":
                    assert all(r["icePixels"]>0 for r in rows if r["ice"]>0)
                else:
                    assert all(len(r["visible"])==6 for r in rows if r["rim"]>0)
            for t,image in new_images.items():
                if side==1 or key=="WS14" and t in (120,240):
                    images.append((side,t,old_images[t],image))
            report[f"{key}/{side}"]={
                "ticks":len(rows),"allHpAndDamageFramesMatch":True,
                "foregroundFrames":sum("width" in r for r in rows),
                "minimumVisibleIcePixels":min((round(r["icePixels"]) for r in rows if r.get("icePixels",0)>0 and r["ice"]>0),default=None),
                "minimumVisiblePixelsPerTornadoColor":{
                    shade:min(round(r["visible"][shade]) for r in rows if r["rim"] and "visible" in r)
                    for shade in sorted({color for r in rows for color in (r.get("visible") or {})})},
                "oldWidePanels":sum(r.get("wide",0) for r in old_rows),
                "newWidePanels":sum(r.get("wide",0) for r in rows),
                "peakRectangles":max(r["count"] for r in rows if "count" in r),
                "minWidth":min(r["width"] for r in rows if "width" in r),
                "framesWithIce":sum(r["ice"]>0 for r in rows),
                "framesWithRoute":sum(r["route"]>0 for r in rows),
                "framesWithTornadoSprite":sum(r["rim"]>0 for r in rows),
                "samples":[{"tick":n["tick"],"oldWidth":o["width"],"width":n["width"],
                            "oldRuns":o["count"],"runs":n["count"]}
                           for o,n in zip(old_rows,rows) if n["tick"] in new_images],
            }
        width,height=images[0][2].size
        cols=2; sheet=Image.new("RGB",(cols*width*2,((len(images)+cols-1)//cols)*(height+20)),"#211e2d")
        draw=ImageDraw.Draw(sheet)
        for index,(side,t,old,new) in enumerate(images):
            x=index%cols*width*2;y=index//cols*(height+20)
            draw.text((x+4,y+3),f"{key}   side {side:+}    frame {t}      prior",fill="white")
            draw.text((x+width+4,y+3),"updated",fill="white")
            sheet.paste(old,(x,y+20));sheet.paste(new,(x+width,y+20))
        sheet.save(args.out/f"{key}.png")
    (args.out/"contacts-and-foreground.json").write_text(json.dumps(report,indent=2)+"\n","utf8")
    print([(k,g["ticks"],max(r["runs"] for r in g["samples"])) for k,g in report.items()])
if __name__=="__main__":main()
