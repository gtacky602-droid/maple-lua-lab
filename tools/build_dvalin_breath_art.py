"""Extract Dvalin's WD03 breath pieces from the creator's order 12 reference sheet.

The sheet has three breath rows (rise, emit, decay) with start / narrow / wide / end
tiles, and three ground marks (omen, active, fade). Each piece is reduced to a
2 px grid with three ink levels and written into weekly-dvalin.lua between markers.
Sizes follow ART_REQUESTS order 12: mouth 32 px, repeatable breath 16 px, floor end
76 px wide inside the 76 x 90 hit box (a 32 x 60 falling column and a 76 x 30 mark).
"""
import argparse
import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

BEGIN = ' -- Sheet 12 breath art begin'
END = ' -- Sheet 12 breath art end'
SHA256 = '3c6ad4acaff1b10a9fb9a80e79251e7b38898f998d90453a07e665779b49cc81'
STEP = 2
# Tight boxes of the green pixels (g - r > 40) on the 1448 x 1086 sheet.
TILES = {
    'rise': {'start': (214, 461, 423, 526), 'narrow': (473, 473, 756, 513)},
    'emit': {'start': (214, 577, 443, 663), 'narrow': (473, 589, 765, 651), 'end': (1188, 583, 1424, 649)},
    'decay': {'start': (213, 711, 423, 771), 'narrow': (474, 727, 756, 761)},
}
MARKS = {'omen': (48, 904, 458, 1063), 'active': (518, 902, 938, 1066), 'fade': (995, 906, 1403, 1061)}


def cells(image, box, size, rotate=False):
    region = image.crop(box)
    if rotate:
        # Clockwise: the breath that flows left to right now falls top to bottom.
        region = region.transpose(Image.Transpose.ROTATE_270)
    w, h = size
    arr = np.asarray(region.resize((w, h), Image.Resampling.BOX), dtype=int)
    r, g, _ = arr.transpose((2, 0, 1))
    intensity = g - r
    pixels = np.where(intensity > 120, 3, np.where(intensity > 60, 2, np.where(intensity > 18, 1, 0)))
    assert all(np.count_nonzero(pixels[:, k * w // 3:(k + 1) * w // 3]) for k in range(3)), box
    return [''.join(map(str, row)) for row in pixels]


def scaled(box, width=None, height=None):
    bw, bh = box[2] - box[0], box[3] - box[1]
    if width:
        return width // STEP, max(1, round(width * bh / bw / STEP))
    return max(1, round(height * bw / bh / STEP)), height // STEP


def lua_rows(rows):
    return '{' + ','.join(repr(row) for row in rows) + '}'


def build(sheet):
    assert hashlib.sha256(sheet.read_bytes()).hexdigest() == SHA256
    image = Image.open(sheet).convert('RGB')
    out = [BEGIN, ' local breathArt={']
    for phase, tiles in TILES.items():
        out.append(f'  {phase}={{')
        out.append('   start=' + lua_rows(cells(image, tiles['start'], scaled(tiles['start'], width=32))) + ',')
        out.append('   narrow=' + lua_rows(cells(image, tiles['narrow'], scaled(tiles['narrow'], height=16))) + ',')
        if 'end' in tiles:
            out.append('   fall=' + lua_rows(cells(image, tiles['end'], (32 // STEP, 60 // STEP), rotate=True)) + ',')
        out.append('  },')
    out.append('  mark={')
    for name, box in MARKS.items():
        out.append(f'   {name}=' + lua_rows(cells(image, box, (76 // STEP, 30 // STEP))) + ',')
    out.extend(['  },', ' }', END])
    return '\n'.join(out)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('sheet', type=Path)
    p.add_argument('lua', type=Path)
    a = p.parse_args()
    s = a.lua.read_text(encoding='utf8')
    start = s.find(BEGIN)
    if start != -1:
        s = s[:start] + s[s.index(END, start) + len(END) + 1:]
    anchor = ' local function breathCue('
    assert s.count(anchor) == 1
    a.lua.write_text(s.replace(anchor, build(a.sheet) + '\n' + anchor), encoding='utf8')
