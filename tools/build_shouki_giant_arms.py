"""Build palette grids from the ten labelled detachable parts on the supplied WN sheet."""
import argparse
import base64
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import zlib
from PIL import Image

# Bounds measured on the 1536 x 1024 reference; left/right follow the sheet labels.
BOUNDS={
 'leftShoulder':(422,158,535,328),'rightShoulder':(538,158,658,328),
 'leftUpper':(684,169,767,322),'rightUpper':(772,169,871,322),
 'leftElbow':(885,185,974,293),'rightElbow':(974,185,1076,293),
 'leftForearm':(1086,157,1176,325),'rightForearm':(1180,157,1283,325),
 'leftFist':(1295,180,1405,308),'rightFist':(1409,180,1526,308)}
def isolate(image,box):
    tile=image.crop(box).convert('RGB')
    w,h=tile.size
    # Only discard near-white background connected to the perimeter. Internal
    # whites (knuckles, metal highlights) are deliberately preserved.
    outside=set()
    todo=deque([(x,0) for x in range(w)]+[(x,h-1) for x in range(w)]
               +[(0,y) for y in range(h)]+[(w-1,y) for y in range(h)])
    while todo:
        x,y=todo.popleft()
        if not(0<=x<w and 0<=y<h) or (x,y) in outside:continue
        rgb=tile.getpixel((x,y))
        if min(rgb)<232 or max(rgb)-min(rgb)>21:continue
        outside.add((x,y));todo.extend([(x-1,y),(x+1,y),(x,y-1),(x,y+1)])
    mask=Image.new('L',(w,h),255)
    for pt in outside: mask.putpixel(pt,0)
    # Exclude incidental sheet dividers and bits of labels using the largest component.
    on=set((x,y) for y in range(h) for x in range(w) if mask.getpixel((x,y)))
    body=set()
    while on:
        seed=on.pop()
        q=[seed];group={seed}
        while q:
            x,y=q.pop()
            for pt in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)]:
                if pt in on:on.remove(pt);group.add(pt);q.append(pt)
        if len(group)>len(body):body=group
    mask=Image.new('L',(w,h))
    for pt in body:mask.putpixel(pt,255)
    tile.putalpha(mask)
    return tile.crop(mask.getbbox())

def build(sheet, *, shared_palette=True):
    image=Image.open(sheet)
    if image.size!=(1536,1024): raise ValueError('unexpected giant arm sheet dimensions')
    parts={name:isolate(image,box) for name,box in BOUNDS.items()}
    colors=[p[:3] for part in parts.values() for p in part.get_flattened_data() if p[3]]
    strip=Image.new('RGB',(len(colors),1));strip.putdata(colors)
    palettes={}
    for size in (12,16):
        lookup=strip.quantize(colors=size,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
        # Repeat the last colour in PIL's remaining palette slots rather than
        # allowing their implicit black to become an extra colour.
        defined=lookup.getpalette()[:size*3]
        table=Image.new('P',(1,1))
        table.putpalette(defined+defined[-3:]*(256-size))
        palettes[size]=table
    poses={}
    for name,box in BOUNDS.items():
        part=parts[name]
        profiles={}
        for profile,max_w,colors in [('legacy',36,16),('h48c32',28,16),('h32c16',20,12)]:
            w=max_w
            h=max(1,round(w*part.height/part.width))
            scaled=part.resize((w,h),Image.Resampling.NEAREST)
            points=list(scaled.get_flattened_data())
            opaque=[c[:3] for c in points if c[3]]
            strip=Image.new('RGB',(len(opaque),1));strip.putdata(opaque)
            if shared_palette:
                small=strip.quantize(palette=palettes[colors],dither=Image.Dither.NONE)
            else:
                small=strip.quantize(colors=colors,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
            palette=small.getpalette();indices=small.tobytes();keys=sorted(set(indices))
            remap={k:i+1 for i,k in enumerate(keys)};items=iter(indices)
            plane=bytes(remap[next(items)] if c[3] else 0 for c in points)
            blob=b''.join(bytes(palette[k*3:k*3+3]) for k in keys)+plane
            data=zlib.compress(blob,level=9,wbits=-15)
            profiles[profile]={'width':w,'height':h,'colors':len(keys),'data':base64.b64encode(data).decode()}
        poses[name]={'anchorX':.5,'box':[0,0,part.width,part.height],'sheetRegion':box,'profile':profiles}
    return {'paletteScope':'shared across all ten parts' if shared_palette else 'per part','sourceSheet':sheet.name,'sourceSha256':sha256(sheet.read_bytes()).hexdigest(),'poses':poses}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('sheet',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    args.output.write_text(json.dumps(build(args.sheet),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
