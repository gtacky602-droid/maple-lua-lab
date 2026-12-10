"""Compare all fallback poses and print exact ordered run hashes for two packed VMs."""
import argparse,hashlib,json
from pathlib import Path
from audit_packed_roar import load_engine

def profiles(base,override):
    vm,ctx=load_engine(base,override)
    out={}
    for name,art in ctx.C.canopySheetArt.items():
        for quality in ['legacy','h32c16']:
            profile=art.profiles[quality]
            sha=hashlib.sha256()
            for i in range(1,len(profile.runs)+1):
                rect=profile.runs[i]
                sha.update(bytes(rect[j] for j in range(1,5))+bytes.fromhex(rect[5][1:]))
            out[f'{name}/{quality}']={'width':profile.width,'height':profile.height,'runs':len(profile.runs),'sha256':sha.hexdigest()}
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ['base','candidate','out']:parser.add_argument(key,type=Path)
    args=parser.parse_args()
    stock=profiles(args.base,args.base)
    assert stock==profiles(args.base,args.candidate)
    args.out.write_text(json.dumps(stock,indent=2,sort_keys=True)+'\n')

