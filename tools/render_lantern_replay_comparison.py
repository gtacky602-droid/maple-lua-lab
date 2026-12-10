"""Render final foreground crops at six real combat ticks in both packed stages."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw
from audit_canopy_standard_cost import SIM
from audit_packed_roar import load_engine
from measure_canopy_native_cleanup import to_image

CASES=[('LanternShell',7,'idle'),('LanternClose',107,'fold'),('LanternShell',152,'swayLeft'),
       ('LanternShell',0,'swayRight'),('LanternFinal',37,'cracked'),('LanternFinal',164,'settled')]

def capture(base,fixture):
    lua,ctx=load_engine(base,base)
    text=(base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    lua.execute(text+'ctx.raster=raster;ctx.bindState=function(st)s=st end\nend')(ctx)
    q=next(s for s in fixture.read_text(encoding='utf8').splitlines() if s.startswith('local rectAuditCases='))
    fixtures=lua.execute('return '+q.split('=',1)[1])
    runner=lua.eval(SIM.split(' local poseNames={}')[0]+"""
 local call=C.drawFieldDisplayArt
 for t=1,limit do C.frame(s,'sprite','h64c32');C.step(s,1/60,{}) end
 local x,y,name,items
 C.drawFieldDisplayArt=function(f,a,px,py,...)
   for k,art in pairs(C.lanternSheetArt) do if art==a then x,y,name=px,py,k end end
   return call(f,a,px,py,...)
 end
 local frame=C.frame(s,'sprite','h64c32')
 C.drawFieldDisplayArt=call
 return ctx.raster(frame,640,360),x,y,name
end""")
    result=[]
    for case,tick,expected in CASES:
        item=next(v for v in fixtures.values() if v.id==('LanternShell' if case=='LanternClose' else case))
        item.approach=case=='LanternClose'
        runs,x,y,name=runner(ctx,item,tick)
        assert name==expected,(name,expected)
        left,top=round(x-85),round(y-171)
        result.append(to_image(runs,640).crop((left,top,left+170,top+177)))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['base','candidate','fixture','out']:p.add_argument(name,type=Path)
    a=p.parse_args()
    panels=Image.new('RGB',(680,606),'#242936')
    pen=ImageDraw.Draw(panels)
    for n,shots in enumerate(zip(capture(a.base,a.fixture),capture(a.candidate,a.fixture))):
        left=(n%2)*340;top=(n//2)*202
        case,tick,pose=CASES[n]
        pen.text((left+5,top+4),f'{pose} / tick {tick}    R490 | R491',fill='white')
        for i,image in enumerate(shots):panels.paste(image,(left+170*i,top+23),image)
    panels.save(a.out)
