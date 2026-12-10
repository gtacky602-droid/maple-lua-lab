"""Compare actual R453 composed pixels with separately expanded per-tile rectangles."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from runtime import ROOT
from experience import LEVELS
from tools.staged_weekly_test_support import staged_runtime


def pixels(runs,width):
    height=width*9//16
    img=Image.new('RGBA',(width,height))
    draw=ImageDraw.Draw(img)
    for i in range(1,len(runs)+1):
        run=runs[i]
        x,y,w,h=map(float,[run[j] for j in range(1,5)])
        left,top=round(x*width/960),round(y*height/540)
        right,bottom=round((x+w)*width/960),round((y+h)*height/540)
        draw.rectangle((left,top,right-1,bottom-1),fill=run[5])
    backdrop = Image.new('RGBA', img.size, 'black')
    return Image.alpha_composite(backdrop, img).convert('RGB')

def instrument(gil,patched):
    tmp=tempfile.TemporaryDirectory()
    path=Path(tmp.name)
    for lua in patched.glob('*.lua'):
        source=lua.read_text(encoding='utf8')
        if lua.name=='MapleView.lua':
            anchor='local workshop,workshopIndex=nil,1'
            assert source.count(anchor)==1
            source=source.replace(anchor,'ctx.fitForeground=fitForeground;ctx.raster=raster\n'+anchor)
        (path/lua.name).write_text(source,encoding='utf8')
    ctx,lua=staged_runtime(gil,path,tuple(p.stem for p in path.glob('*.lua')))
    return ctx,lua,tmp


# Rectangles use the pre-sliced opaque grid and the same screen-space transform.
# No asset lookup, full image, or cropped-box fallback enters this oracle.
EXPAND="""function(C,f,kind)
 local result={}
 for _,d in ipairs(f.draws) do
  local tile=C.nativeWeeklyPoseTiles and C.nativeWeeklyPoseTiles[d]
  if not tile then result[#result+1]=d
  elseif kind=='old' then
   local copy={};for k,v in pairs(d) do copy[k]=v end
   result[#result+1]=copy
  else
   local _,p=next(tile.profiles)
   local x=d.x-d.w/2;local y=d.y-d.h
   for _,r in ipairs(p.runs) do
    local col=d.flip and p.width-r[1]-r[3] or r[1]
    result[#result+1]={kind='rect',x=x+d.w*col/p.width,y=y+d.h*r[2]/p.height,
                       w=d.w*r[3]/p.width,h=d.h*r[4]/p.height,color=r[5]}
   end
  end
 end
 local out={};for k,v in pairs(f)do out[k]=v end;out.draws=result;return out
end"""


def frame_report(ctx,lua,s,key,at):
    C=ctx.C
    frame=C.frame(s,'sprite','h64c32')
    expand=lua.eval(EXPAND)
    oracle=expand(C,frame,'rect')
    old=expand(C,frame,'old')
    fitted,width=ctx.fitForeground(frame,5504)
    fixed=ctx.raster(frame,640,360)
    snapshots=[pixels(r,640) for r in [ctx.raster(old,640,360),fixed,ctx.raster(oracle,640,360)]]
    a,b,c=[np.asarray(im) for im in snapshots]
    valid=np.any(b!=a,axis=2)
    assert np.array_equal(b,c),(key,at,np.any(b!=c,axis=2).sum())
    tiles=lua.eval('function(C,f) local n=0;for _,d in ipairs(f.draws)do if C.nativeWeeklyPoseTiles[d]then n=n+1 end end;return n end')(C,frame)
    assert tiles>0 and valid.any()
    return {'tick':at,'tiles':tiles,'oldFallbackDifferentPixels':int(valid.sum()),'oracleDifferentPixels':0,
            'full640':len(fixed),'fitWidth':width,'fitCount':len(fitted),'headroom':5504-len(fitted),
            'hp':s.actors[1].hp,'sha256':hashlib.sha256(b.tobytes()).hexdigest()},snapshots[:2]


def setup_boss(C,lua,boss,move):
    row=next(x for x in json.loads((ROOT/'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'] if x['controller']==boss)
    s=C.new(12);C.action(s,'story_start')
    C.grantExp(s,LEVELS[(24 if boss=='andrius' else 20)-1]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'mond-town');C.action(s,'story_accept:'+boss+'-weekly-commission')
    C.enterStoryNode(s,row['node'])
    w=s.weeklySlots[row['id']];w.phase='combat'
    if boss=='andrius': w.awakened,w.transitioned,w.stage=True,True,'P2'
    m=row['moves'][move]
    w.cast=lua.table_from(dict(move=m,tick=0,origin=w.primary.x,originY=w.primary.y,dir=1,variant='melee',
        total=m['total'],seen=[{},{},{}],counts={},bolts={}),recursive=True)
    s.actors[2].hp=0
    a1=s.actors[1];a1.x,a1.y,a1.ground,a1.inv=436,480,True,0
    return s,w


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('gil',type=Path);p.add_argument('patched',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args()
    ctx,lua,tmp=instrument(a.gil.resolve(),a.patched.resolve())
    C=ctx.C
    canvas=Image.new('RGB',(960,600))
    rows={}
    for idx,(boss,move,ticks) in enumerate([('andrius','WA10',[96,108,138,168]),('dvalin','WD03',[75,90,130,180])]):
        s,w=setup_boss(C,lua,boss,move)
        rows[move]=[]
        for tick in ticks:
            while w.cast.tick<tick:C.step(s,1/60,lua.table())
            rec,ims=frame_report(ctx,lua,s,move,tick)
            rows[move].append(rec)
            if tick==ticks[1]:
                for i,im in enumerate(ims):
                    canvas.paste(im.resize((480,270),Image.Resampling.NEAREST),(480*i,300*idx+25))
                    ImageDraw.Draw(canvas).text((480*i+6,300*idx+6),f"{move} tick {tick} / "+['R453 packed fallback','Actual tile / pixel oracle'][i])
    rows['baselineGilSha256']=hashlib.sha256(a.gil.read_bytes()).hexdigest()
    a.out.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    canvas.save(a.out.with_suffix('.png'))
