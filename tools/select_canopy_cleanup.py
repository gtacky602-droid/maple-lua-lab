"""Select six h48c32 changes and re-encode them in the original indexed bitmap format."""
import argparse
import base64
import copy
import json
from pathlib import Path
import zlib
from audit_boss_raster import compare,render,runs
import numpy as np

def select(base,trial):
    candidate=copy.deepcopy(base)
    for pose,original in base['poses'].items():
        expected=original['profile']['h48c32']
        data=trial['poses'][pose]
        quality,_=compare(original,data,'h48c32')
        required=['outline','anchor','ground','color','size','countRegression']
        assert all(quality['checks'][k] for k in required),(pose,quality)
        g=data['profiles']['h48c32']
        rgba=render(g,runs(g))
        mask=rgba[:,:,3]!=0
        colors,indices=np.unique(rgba[:,:,:3][mask],axis=0,return_inverse=True)
        assert len(colors)<=32
        plane=np.zeros(mask.shape,dtype='uint8')
        plane[mask]=indices.reshape(-1)+1
        buffer=colors.tobytes()+plane.tobytes()
        grid={'width':g['width'],'height':g['height'],'colors':len(colors),
              'data':base64.b64encode(zlib.compress(buffer,level=9,wbits=-15)).decode('ascii')}
        assert (expected['width'],expected['height'])==(grid['width'],grid['height'])
        assert np.array_equal(render(grid,runs(grid)),rgba)
        candidate['poses'][pose]['profile']['h48c32']=grid
    return candidate

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('baseline',type=Path);p.add_argument('trial',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    read=lambda path:json.loads(path.read_text(encoding='utf8'))
    selected=select(read(a.baseline),read(a.trial))
    a.output.parent.mkdir(exist_ok=True,parents=True)
    a.output.write_text(json.dumps(selected,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
