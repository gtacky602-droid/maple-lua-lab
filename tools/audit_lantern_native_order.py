"""Compare the six native h48 draw sequences with the accepted asset and all fallback quality levels."""
import argparse,gzip,hashlib,json
from pathlib import Path
from audit_packed_roar import load_engine
from audit_boss_raster import runs

def digest(rows):
    h=hashlib.sha256()
    for x,y,w,height,color in rows:
        h.update(bytes([x,y,w,height])+bytes.fromhex(color[1:]))
    return h.hexdigest()

def profile_records(base):
    vm,ctx=load_engine(base,base)
    result={}
    for pose,art in ctx.C.lanternSheetArt.items():
        result[pose]={}
        for name in ['h48c32','legacy','h32c16']:
            obj=art.profiles[name]
            ordered=([obj.runs[i][j] for j in range(1,6)] for i in range(1,len(obj.runs)+1))
            result[pose][name]=dict(width=obj.width,height=obj.height,count=len(obj.runs),sha256=digest(ordered))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['parent','candidate','out']:p.add_argument(key,type=Path)
    a=p.parse_args()
    stock,new=profile_records(a.parent),profile_records(a.candidate)
    approved=json.loads(gzip.decompress(Path('evidence/lantern-projected-r487/candidate-profiles.json.gz').read_bytes()))
    assert set(approved)==set(stock)==set(new)
    for pose,row in approved.items():
        assert new[pose]['h48c32']==dict(width=row['width'],height=row['height'],count=1200,sha256=digest(runs(row)))
        assert all(stock[pose][k]==new[pose][k] for k in ['legacy','h32c16'])
    a.out.write_text(json.dumps({'parent':stock,'candidate':new},indent=2)+'\n',encoding='utf8')
