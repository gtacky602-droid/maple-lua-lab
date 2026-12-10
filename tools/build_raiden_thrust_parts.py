"""Sample straight-thrust warning, flash and remnant parts from both rows of sheet 26."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_fill_holes

SOURCE = '06d44ce16d96d7cef4d60ece0e677b20434b1246ba084c0b03762d85721508d3'
# Root, shaft and tip share one vertical baseline within each phase.
CROPS = {
    'right': {
        'warning': [(155,671,280,753,14,10), (298,671,459,753,12,10), (476,671,584,753,14,10)],
        'flash': [(619,657,750,773,16,15), (757,657,924,773,12,15), (930,657,1064,773,18,15)],
        'remnant': [(1085,676,1194,752,14,10), (1217,676,1280,752,9,10), (1452,676,1501,752,8,10)],
    },
    'left': {
        'warning': [(470,885,596,969,14,10), (291,885,456,969,12,10), (169,885,279,969,14,10)],
        'flash': [(931,870,1061,988,16,15), (757,870,925,988,12,15), (620,870,751,988,18,15)],
        'remnant': [(1400,889,1511,965,14,10), (1317,889,1378,965,9,10), (1098,889,1143,965,8,10)],
    },
}


def sample(image, box, facing):
    x0,y0,x1,y1,width,height = box
    crop = image.crop((x0,y0,x1,y1)).convert('RGB')
    if facing == 'left':
        # Store each row root-first. The Lua renderer places it in world space.
        crop = crop.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    red,green,blue = np.array(crop,dtype=np.int16).transpose(2,0,1)
    ink = binary_fill_holes((blue-green > 21) & (blue-red > 9))
    size = (width,height)
    density = np.asarray(Image.fromarray(ink.astype('uint8')*255).resize(size,Image.Resampling.BOX))
    tones = np.asarray(Image.fromarray(green.astype('uint8')).resize(size,Image.Resampling.BOX))
    indices = np.where(density<69, 0, np.digitize(tones,[77,153,222])+1)
    assert (indices>0).any(), (facing,box)
    return [''.join('.1234'[v] for v in row) for row in indices]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sheet',type=Path)
    parser.add_argument('lua',type=Path)
    args = parser.parse_args()
    assert hashlib.sha256(args.sheet.read_bytes()).hexdigest() == SOURCE
    lines = [' local thrustParts={']
    with Image.open(args.sheet) as sheet:
        for facing,phases in CROPS.items():
            for phase,boxes in phases.items():
                lines.append(f'  {facing}_{phase}={{')
                for box in boxes:
                    rows = ', '.join(repr(row) for row in sample(sheet,box,facing))
                    lines.append('   {'+rows+'},')
                lines.append('  },')
    lines.append(' }')
    args.lua.write_text('\n'.join(lines)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
