"""Show original/candidate packed foregrounds rendered over a neutral matte."""
from argparse import ArgumentParser
from pathlib import Path
from PIL import Image,ImageDraw
from audit_packed_roar import load_engine
from audit_native_azhdaha import FIXTURE
from runtime import native

CASES=(('WZ02',100),('WZ04.infused',130),('WZ05.cryo',175),('WZ09',349))
def sample(base,overlay):
    lua,ctx=load_engine(base,overlay)
    src=(base/'MapleView.lua').read_text(encoding='utf8')
    marker='local workshop,workshopIndex=nil,1'
    assert src.count(marker)==1
    lua.execute(src.split(marker)[0]+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground\nend')(ctx)
    lua.globals().fixture=lua.eval(FIXTURE)
    spec=next(b for b in ctx.refs[547].values() if b.controller=='azhdaha')
    fn=lua.eval("""function(ctx,spec,key,tick)
      local s=fixture(ctx,spec,key,1)
      for t=1,tick do ctx.C.step(s,1/60,{}) end
      return ctx.fitForeground(ctx.C.frame(s,'sprite','h64c32'),5504)
    end""")
    views={}
    for key,t in CASES:
        shapes,width=fn(ctx,spec,key,t)
        pic=Image.new('RGB',(width,width*9//16),'#283340')
        painter=ImageDraw.Draw(pic,'RGBA')
        for x,y,w,h,color in native(shapes):
            l,r=round(x*width/960),round((x+w)*width/960)-1
            top,bottom=round(y*width/960),round((y+h)*width/960)-1
            if r>=l and bottom>=top:painter.rectangle((l,top,r,bottom),fill=color)
        views[key]=pic.resize((480,270),Image.Resampling.NEAREST)
    return views

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('base',type=Path);p.add_argument('overlay',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--labels', nargs=2, metavar=('BEFORE', 'AFTER'),
                   default=('R465 foreground', 'Candidate foreground'))
    a=p.parse_args()
    old,new=sample(a.base,a.base),sample(a.base,a.overlay)
    panel=Image.new('RGB',(976,4*306+27),'#192431');draw=ImageDraw.Draw(panel)
    draw.text((6,6),a.labels[0],fill='#f1e9d7')
    draw.text((494,6),a.labels[1],fill='#f1e9d7')
    for i,(key,t) in enumerate(CASES):
        y=27+i*306
        draw.text((6,y),f'{key}  tick {t}',fill='#f1e9d7')
        panel.paste(old[key],(4,y+20));panel.paste(new[key],(492,y+20))
    panel.save(a.out)
