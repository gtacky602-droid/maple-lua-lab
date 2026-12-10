"""Write verified offline candidates plus counts for the real chapter sprite profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from packed_poses import bitmap_grid
from rect_decompose import optimize

def compare(source, dest):
    asset=json.loads(source.read_text(encoding='utf8'))
    out=dict(asset,poses={})
    rows=[]
    for pose,meta in asset['poses'].items():
        result={k:v for k,v in meta.items() if k!='profile'}
        result['profiles']={}
        for name,p in meta['profile'].items():
            grid=bitmap_grid(p['width'],p['height'],p['colors'],p['data'])
            new,method,counts=optimize(grid)
            result['profiles'][name]=new
            rows.append({'pose':pose,'profile':name,'method':method,**counts,'selected':len(new['runs']),'differentPixels':0})
        out['poses'][pose]=result
    dest.mkdir(parents=True,exist_ok=True)
    candidate=dest/source.name
    candidate.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    return {'source':source.name,'sourceHash':hashlib.sha256(source.read_bytes()).hexdigest(),
        'candidateHash':hashlib.sha256(candidate.read_bytes()).hexdigest(),'rows':rows}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('sources',nargs='+',type=Path)
    args=parser.parse_args()
    reports=[compare(p,args.output) for p in args.sources]
    (args.output/'comparison.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for r in reports:
        print(r['source'],sum(v['existing'] for v in r['rows']),sum(v['selected'] for v in r['rows']))
