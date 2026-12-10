"""Extract the nine floor-only wind effects from the creator's order 11 reference."""
import argparse
import hashlib
from pathlib import Path
from PIL import Image
import numpy as np

BEGIN=" -- Sheet 11 floor marks begin"
END=" -- Sheet 11 floor marks end"
CROPS=(
 ((187,832,319,870),(138,888,376,952),(86,961,450,1064)),
 ((659,832,795,870),(611,888,850,952),(553,961,931,1064)),
 ((1148,832,1277,870),(1084,888,1342,952),(1041,961,1407,1064)),
)
def build(sheet):
    assert hashlib.sha256(sheet.read_bytes()).hexdigest()=="f854e1ebbbabfef80d72e4880d3d0bc0f7ee6b64b6da88f64f9f8cf9390640a3"
    image=Image.open(sheet).convert('RGB')
    result=[BEGIN,' local floorMarks={']
    for phase,boxes in enumerate(CROPS):
        result.append('  {')
        for i,box in enumerate(boxes):
            w=(34,58,86)[i]
            region=image.crop(box)
            h=round(w*region.height/region.width)
            arr=np.asarray(region.resize((w,h),Image.Resampling.BOX),dtype=int)
            r,g,b=arr.transpose((2,0,1))
            intensity=b-r
            pixels=np.where(intensity>100,3,np.where(intensity>53,2,np.where(intensity>16,1,0)))
            rows=[''.join(map(str,row)) for row in pixels]
            assert all(np.count_nonzero(pixels[:,k*w//3:(k+1)*w//3])>0 for k in range(3))
            result.append('   {'+','.join(repr(row) for row in rows)+'},')
        result.append('  },')
    result.extend([' }',""" local floorInk={
  {'#73b1d0','#66c4ed','#429ed9'},
  {'#acfcff','#55d7ff','#248ee4'},
  {'#7db9d0','#78cbe5','#5ab6d9'},
 }
 local function drawRoarMarks(layer,c,t,floor,put)
  local wave=t<128 and 1 or t<158 and 2 or 3
  local age=t-(78+wave*30)
  if age < -24 or age>=22 then return end
  local phase=age<0 and 1 or age<12 and 2 or 3
  local rows=floorMarks[phase][wave]
  local step=3
  local left=c.origin-#rows[1]*step/2
  local top=floor-5-#rows*step
  for iy,row in ipairs(rows) do
   local ix=1
   while ix<=#row do
    local ink=row:sub(ix,ix)
    local last=ix+1
    while last<=#row and row:sub(last,last)==ink do last=last+1 end
    if ink~='0' then put(layer,left+(ix-1)*step,top+(iy-1)*step,(last-ix)*step,step,floorInk[phase][tonumber(ink)]) end
    ix=last
   end
  end
 end""",END])
    return '\n'.join(result)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('sheet',type=Path)
    p.add_argument('lua',type=Path)
    a=p.parse_args()
    s=a.lua.read_text(encoding='utf8')
    start=s.find(BEGIN)
    if start!=-1:
        s=s[:start]+s[s.index(END,start)+len(END)+1:]
    anchor=' function wolf.observe('
    assert s.count(anchor)==1
    a.lua.write_text(s.replace(anchor,build(a.sheet)+'\n'+anchor),encoding='utf8')

