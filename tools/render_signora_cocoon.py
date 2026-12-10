"""Capture the complete fitted native foreground around both cocoon pressure columns."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw
from audit_packed_roar import ROOT
from measure_canopy_native_cleanup import to_image

COLLECT = """function(ctx, side, save)
 local rows={}
 return function(t,s)
  if t<227 or t>306 then return end
  ctx.bindState(s)
  local f=ctx.C.frame(s,'sprite','h64c32')
  local out,width=ctx.fitForeground(f,5504)
  local lo,top,hi,bottom=960,540,0,0
  local area=0
  for i=1,#out do
   local r=out[i]
   if r[5]=='#ffe8ae' or r[5]=='#ffdf83' or r[5]=='#f68053' then
    lo=math.min(lo,r[1]); top=math.min(top,r[2])
    hi=math.max(hi,r[1]+r[3]);bottom=math.max(bottom,r[2]+r[4])
    area=area+r[3]*r[4]
   end
  end
  rows[#rows+1]={tick=t,fitWidth=width,runs=#out,camera=s.camera,area=area,
                 bbox=area>0 and {lo,top,hi,bottom} or nil}
  if t==228 or t==240 or t==300 then save(t,s.camera,out,width) end
 end,rows
end"""

def measure(readback,out,stage):
    from audit_packed_roar import load_engine
    from runtime import native
    vm,ctx=load_engine(readback,readback)
    source=(readback/'MapleView.lua').read_text(encoding='utf8')
    marker='local workshop,workshopIndex=nil,1'
    assert source.count(marker)==1
    vm.execute(source.split(marker)[0]+'ctx.bindState=function(v)s=v end;ctx.fitForeground=fitForeground;ctx.raster=raster\nend')(ctx)
    ctl=ctx.modules['weekly-signora']()(ctx.C)
    frames,*_=vm.execute((ROOT/'tools/audit_signora_cocoon.lua').read_bytes())(ctx.C,ctl)
    output={}
    for side,label in [(-1,'L'),(1,'R')]:
        def capture(t,camera,runs,width):
            surface=to_image(runs,width)
            center=round((383 if side<0 else 577)-camera)
            surface.crop((center-119,332,center+119,507)).save(out/f'{stage}-{label}-{t}.png')
        callback,rows=vm.eval(COLLECT)(ctx,side,capture)
        frames('WS08',side,callback)
        actual=native(rows)
        assert len(actual)==80 and all(r['runs']<=5504 for r in actual)
        output[label]=actual
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior',type=Path)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    all_rows={}
    for stage,readback in [('R488',args.prior),('R489',args.candidate)]:
        all_rows[stage]=measure(readback,args.out,stage)
    errors=[]
    for side,trace in all_rows['R489'].items():
        center=383 if side=='L' else 577
        for r in trace:
            b=r.get('bbox')
            if r['tick'] in (227,306):
                assert b is None
                continue
            assert b, (r,side)
            target=[center-r['camera']-31,381,center-r['camera']+31,480]
            errors.append(max(abs(a-b)*r['fitWidth']/960 for a,b in zip(b,target)))
    result={'maxOuterErrorPhysicalPx':max(errors),'framesPerStage':160,'traces':all_rows}
    (args.out/'foreground.json').write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
    panel=Image.new('RGB',(238*3,200*2),'#232735')
    ink=ImageDraw.Draw(panel)
    for row,stage in enumerate(('R488','R489')):
        for col,t in enumerate((228,240,300)):
            with Image.open(args.out/f'{stage}-L-{t}.png') as im:
                panel.paste(im,(238*col,200*row+22),im)
            ink.text((238*col+6,200*row+4),f'{stage}  tick {t}',fill='#f3eedc')
    panel.save(args.out/'comparison.png')
    print('peak runs',max(r['runs'] for trace in all_rows['R489'].values() for r in trace),
          'max physical outer error px',result['maxOuterErrorPhysicalPx'])
    assert max(errors)<=1.01
