"""Extract only the elemental impact and dispersal panels from the two creator sheets."""
import hashlib
from pathlib import Path
import sys
import numpy as np
from PIL import Image
# Coordinates on an 820-pixel-wide preview of each 1536x1024 sheet.
BOXES={
 'fireHit':(0,(342,382,551,447),38), 'fireEnd':(0,(603,382,782,445),36),
 'iceHit':(0,(340,470,553,538),38), 'iceEnd':(0,(602,470,795,537),36),
 'thunderTell':(1,(13,120,183,241),24), 'thunderHit':(1,(198,103,367,241),24),
 'thunderEnd':(1,(380,147,529,241),24), 'spark':(1,(641,179,728,241),15),
 'arc':(1,(623,105,742,141),23),
}
def data(paths):
    images=[Image.open(p).convert('RGB') for p in paths]
    expected=['b9ea15e5c68ae61e913753422b2775f1b71bb243c2876da9d3c79deb6acb5743','06d44ce16d96d7cef4d60ece0e677b20434b1246ba084c0b03762d85721508d3']
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]==expected
    lines=[' local impactParts={']
    for name,(n,box,width) in BOXES.items():
        img=images[n]
        crop=img.crop(tuple(round(v*img.width/820) for v in box))
        rgb=np.asarray(crop.resize((width,round(width*crop.height/crop.width)),Image.Resampling.BOX),dtype=int)
        chroma=rgb.max(axis=2)-rgb.min(axis=2)
        light=rgb.mean(axis=2)
        pixels=np.where(chroma<23,0,np.where(light<143,1,np.where(light<202,2,3)))
        assert np.count_nonzero(pixels)>10
        lines.append('  '+name+'={'+','.join(repr(''.join(map(str,row))) for row in pixels)+'},')
    return '\n'.join(lines+[' }'])
if __name__=='__main__':
    a,b,target=map(Path,sys.argv[1:])
    src=target.read_text(encoding='utf8')
    start,end=' -- Impact marks data start',' -- Impact marks data end'
    assert src.count(start)==src.count(end)==1
    target.write_text(src[:src.index(start)]+start+'\n'+data([a,b])+'\n'+src[src.index(end):],encoding='utf8')

