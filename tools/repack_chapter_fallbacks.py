"""Recompress existing fallback profiles of the six canopy poses without changing their inflated bytes."""
import argparse, base64, gzip, json, zlib
from pathlib import Path
from zopfli.zlib import compress

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('asset',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    out={}
    for pose,art in json.loads(a.asset.read_bytes())['poses'].items():
        profiles={}
        for key in ['legacy','h32c16']:
            old=base64.b64decode(art['profile'][key]['data'])
            source=zlib.decompress(old,-15)
            new=compress(source,numiterations=30)[2:-4]
            assert zlib.decompress(new,-15)==source
            if len(new)<len(old):
                profiles[key]=dict(old=base64.b64encode(old).decode(),new=base64.b64encode(new).decode())
        out[pose]=profiles
    a.output.write_text(json.dumps(out))
