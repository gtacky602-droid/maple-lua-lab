"""Measure the ten detached arm parts without comparing them to the entire torso."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import sys
from PIL import Image
from tools.build_shouki_giant_arms import build, isolate
from packed_poses import bitmap_grid

p=argparse.ArgumentParser()
p.add_argument('sheet',type=Path)
p.add_argument('optimizerTools',type=Path,help='directory containing rect_decompose.py')
p.add_argument('output',type=Path)
args=p.parse_args()
sys.path.insert(0,str(args.optimizerTools.resolve()))
from rect_decompose import optimize
root=Path(__file__).resolve().parent
src=root/'assets/shouki-giant-arms-v1.json'
data=json.loads(src.read_text(encoding='utf8'))
sheet=Image.open(args.sheet)
assert data['sourceSha256']==sha256(args.sheet.read_bytes()).hexdigest()
rows=[]
used_by_profile={}
trial=build(args.sheet,shared_palette=False)
for name,part in data['poses'].items():
    bounds=part['sheetRegion']
    raw=sheet.crop(bounds).convert('RGB')
    cropped=isolate(sheet,bounds)
    colors=len(set(c for c in raw.get_flattened_data()))
    foreground=len(set(p[:3] for p in cropped.get_flattened_data() if p[3]))
    for profile,entry in part['profile'].items():
        grid=bitmap_grid(entry['width'],entry['height'],entry['colors'],entry['data'])
        result,method,counts=optimize(grid)
        used={r[4] for r in result['runs']}
        used_by_profile.setdefault(profile,set()).update(used)
        rows.append({'part':name,'profile':profile,'cropRGB':colors,'foregroundRGB':foreground,'opaqueColors':len(used),
          'transparentIndex':0,'dimensions':[entry['width'],entry['height']],
          'rowMergedRuns':counts['existing'],'largest2d':counts['largest2d'],'exactOptimized':len(result['runs']),
          'differentPixels':0,'method':method})
        previous=trial['poses'][name]['profile'][profile]
        before=bitmap_grid(previous['width'],previous['height'],previous['colors'],previous['data'])
        local_result,_,local_counts=optimize(before)
        rows[-1]['partLocalPaletteTrial']={'opaqueColors':len({r[4] for r in local_result['runs']}),
            'rowMergedRuns':local_counts['existing'],'exactOptimized':len(local_result['runs'])}
assert all(len(palette)<=(12 if profile=='h32c16' else 16) for profile,palette in used_by_profile.items())
args.output.write_text(json.dumps({'sharedOpaqueColors':{k:sorted(v) for k,v in used_by_profile.items()},'sheetSha256':data['sourceSha256'],'source':data['sourceSheet'],'profiles':rows,
  'comparisonNote':'Historical torso art includes the waist and all attached limbs. Separate v2 palms depict open hands, not the closed giant fists. No same-size, same-use prior sprite identified.'},indent=2,ensure_ascii=False)+'\n',encoding='utf8')
for profile in ['legacy','h48c32','h32c16']:
    subset=[r for r in rows if r['profile']==profile]
    print(profile,sum(r['rowMergedRuns'] for r in subset),sum(r['exactOptimized'] for r in subset))
