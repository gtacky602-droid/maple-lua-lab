"""Compare the four guard traces and draw a native contact sheet with collision overlays."""
import gzip

import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

source, out = map(Path, sys.argv[1:])
out.mkdir(parents=True, exist_ok=True)

def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))

names = ['base-web', 'r507-native', 'candidate-web', 'r508-native']
combat = read(source / names[0] / 'combat.json.gz')
assert all(read(source / folder / 'combat.json.gz') == combat for folder in names)
before, after = [read(source / f'geometry-{name}.json.gz') for name in ['before','after']]
assert before == after
effects = [read(source / name / 'effect.json.gz') for name in names]
assert effects[0] == effects[1] and effects[2] == effects[3]
assert all(not row[-1] for row in effects[0])
mirrors = {}
for mode, key, side, edge, step, phase, tick, direction, pieces in effects[-1]:
    visible = key in ('baited','quiet') and phase == 'tell' and tick < 48
    assert bool(pieces) == visible
    if visible:
        assert len(pieces) == (10 if tick >= 16 else 6 if key == 'baited' else 7)
        normalized = [(x if direction > 0 else -x-w, y, w, h, color) for x,y,w,h,color in pieces]
        left = min(piece[0] for piece in normalized)
        shape = [(x-left,y,w,h,color) for x,y,w,h,color in normalized]
        pair = (mode,key,edge,step)
        assert mirrors.setdefault(pair,shape) == shape
summary = json.loads((source / 'r508-native/summary.json').read_text())
samples = summary['samples']
visible = [row for row in samples if row[4]]
assert min(row[5] for row in visible)>0
assert all(row[6]==640 for row in samples)
outcome = dict(combatFrames=len(combat),combatSHA256=summary['sha256'],paths=48,geometryCases=len(after),
               geometryFrames=sum(len(rows) for rows in after.values()),geometryChangedFrames=0,
               cueFrames=sum(bool(row[-1]) for row in effects[-1]),reflectedFramePairs=len(mirrors),
               sampledFrames=len(samples),nativeWidth=640,
               visibleChangedPixels=[min(row[5] for row in visible), max(row[5] for row in visible)],
               peakForeground=max(row[7] for row in samples),capacity=5504,
               samples=samples)
(out/'comparison.json').write_text(json.dumps(outcome,indent=2)+'\n',encoding='utf8')
canvas = Image.new('RGB',(1000,4*224),'#17232d')
pen=ImageDraw.Draw(canvas)
for row,(key,side) in enumerate([('baited',-1),('baited',1),('quiet',-1),('quiet',1)]):
    for col,(folder,phase,tick) in enumerate([('r507-native','tell',0),('r508-native','tell',0),('r508-native','tell',23),('r508-native','strike',7)]):
        img=Image.open(source/folder/f'{key}-{side}-{phase}-{tick}.png').convert('RGB')
        if phase=='strike':
            assert any(g[1:3]==[phase,tick] and g[12] for g in after[f'normal/{key}/{side}/0'])
            state=next(r for r in combat if r[:4]==['hard',key,side,False] and r[5:7]==[phase,tick])
            # Image is a 250x199 crop, centered horizontally at the screen-space boss.
            x,lo,hi,ground,height=state[8],*state[14:18]
            ImageDraw.Draw(img).rectangle((lo-x+125,ground-height-286,hi-x+125,ground-286),outline='#4cfd85',width=1)
        label=f'{key} {"L" if side==-1 else "R"} | {folder[:4].upper()} {phase} {tick}'
        pen.text((col*250+5,row*224+5),label,fill='white')
        canvas.paste(img,(col*250,row*224+23))
canvas.save(out/'branches.png')
print(json.dumps({k:v for k,v in outcome.items() if k!='samples'}))


