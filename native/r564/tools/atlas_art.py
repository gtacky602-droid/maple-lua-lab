"""Maple-style, slightly oblique, simplified map rasters (180x100 indexed cells) from HoYoLAB surface tiles.

A map is a box in official map-2 coordinates. The box is drawn squashed vertically (TILT) so that the
land reads as seen from a low angle; south-facing coasts get a cliff face, and forests, peaks, dunes
and snow are drawn as small frontal symbols instead of the tile's own texture.
"""
import colorsys
import os
import random
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

OUTPUTS = Path(os.environ.get('MAPLE_OUTPUTS', 'C:/Users/tacky/Documents/genshin/outputs'))
ORIGIN = (24207, 16411)
TILE_DIR = OUTPUTS / 'maple-lua-lab-world-routes-v2/work/field-editor-tiles/2/bd70cde160dbd523926208d9fa8961a1'
COLS, ROWS = 180, 100
TILT = 0.75                      # vertical squash of the ground plane
CELL_W, CELL_H = 4.7, 4.45       # screen units per cell in the tiered atlas
ASPECT = COLS * CELL_W / (ROWS * CELL_H) * TILT   # box width / box height in map units

_tiles = defaultdict(dict)
for path in TILE_DIR.glob('*_N*.webp'):
    x, y, suffix = path.stem.split('_')
    _tiles[int(suffix[1:])][(int(x), int(y))] = path
_cache = {}


def _tile(zoom, key):
    if (zoom, key) not in _cache:
        if len(_cache) > 400:
            _cache.clear()
        path = _tiles[zoom].get(key)
        _cache[(zoom, key)] = None if path is None else np.array(Image.open(path).convert('RGBA'))
    return _cache[(zoom, key)]


def mosaic(box, width, height):
    """RGB array (height,width,3) of the box; cells without tiles are the void colour."""
    span = (box[2] - box[0]) / width
    zoom = 1 if span < 10 else 3
    step = 2 ** zoom
    left, top, right, bottom = [(v + ORIGIN[i % 2]) / step for i, v in enumerate(box)]
    x0, y0 = int(np.floor(left / 256)), int(np.floor(top / 256))
    x1, y1 = int(np.floor(right / 256)), int(np.floor(bottom / 256))
    canvas = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256, 3), dtype=np.uint8)
    canvas[:] = (16, 23, 31)
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            t = _tile(zoom, (tx, ty))
            if t is None:
                continue
            rgb = t[:, :, :3].copy()
            rgb[t[:, :, 3] == 0] = (16, 23, 31)
            canvas[(ty - y0) * 256:(ty - y0 + 1) * 256, (tx - x0) * 256:(tx - x0 + 1) * 256] = rgb
    crop = Image.fromarray(canvas).crop((round(left - x0 * 256), round(top - y0 * 256),
                                         round(right - x0 * 256), round(bottom - y0 * 256)))
    return np.array(crop.resize((width, height), Image.Resampling.BOX))


SEA, GRASS, FOREST, SAND, ROCK, SNOW, EMBER, VIOLET, ICE = range(9)


def classify(rgb, span=8.0, blue=ICE):
    f = rgb.astype(float) / 255
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    mx, mn = f.max(-1), f.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    hue = np.zeros_like(mx)
    d = np.maximum(mx - mn, 1e-6)
    hue = np.where(mx == r, ((g - b) / d) % 6, hue)
    hue = np.where(mx == g, (b - r) / d + 2, hue)
    hue = np.where(mx == b, (r - g) / d + 4, hue)
    hue = hue * 60
    out = np.full(mx.shape, GRASS)
    out[(hue >= 95) & (hue < 165)] = FOREST
    out[(hue >= 18) & (hue < 47) & (sat > 0.28)] = SAND
    out[(hue < 18) | (hue >= 330)] = EMBER
    out[(hue >= 225) & (hue < 330) & (sat > 0.18)] = VIOLET
    out[(sat < 0.22) & (mx < 0.72)] = ROCK
    out[(mx > 0.7) & (sat < 0.24)] = SNOW
    out[(mx < 0.42) & (hue >= 60) & (hue < 165)] = FOREST
    out[(hue >= 150) & (hue < 206) & (sat < 0.45) & (mx > 0.5)] = SNOW
    # Blue-grey ground: glacier ice and shaded snow rock, or (blue=VIOLET) Seirai's thunder-scarred earth.
    out[(hue >= 180) & (hue < 225) & (sat >= 0.14) & (sat < 0.62) & (r >= 0.245) & (mx > 0.36)] = blue
    out[(hue >= 180) & (hue < 225) & (sat < 0.3) & (mx > 0.8)] = SNOW
    water = (hue >= 178) & (hue < 206) & (sat > 0.5) & (r < 0.245)
    void = (mx < 0.14) | ((sat < 0.15) & (mx < 0.36))
    cyan = (r < 0.35) & (g > 0.7) & (b > 0.7)
    # Dark specks inside the land (pits, shadows, dark rock) are not the unreleased void: the void is
    # bordered by the cyan line, or runs off the picture, or is large.
    labels, count = ndi.label(void | cyan)
    if count:
        index = range(1, count + 1)
        has_cyan = ndi.maximum(cyan, labels, index) > 0
        size = ndi.sum(void, labels, index)
        rim = np.zeros(count + 1, dtype=bool)
        for strip in (labels[0], labels[-1], labels[:, 0], labels[:, -1]):
            rim[np.unique(strip)] = True
        keep = np.zeros(count + 1, dtype=bool)
        line = ndi.sum(cyan, labels, index)
        keep[1:] = (has_cyan & ((size >= 20) | (line > 60))) | (rim[1:] & (size > 40)) | (size > void.size * 0.02)
        void = void & keep[labels]
        cyan = cyan & keep[labels]
    # The playable-map boundary (grey band, cyan and tan lines) hugs the void: clear a margin around it.
    reach = max(2, int(round(45 / span)))
    edge = ndi.binary_dilation(void | cyan, iterations=reach)
    # The grey band is wider than that margin in places (about 50,61,65: dark, hardly any colour).
    # Follow it outward from the void, then clear the tan line on its inner side.
    band = (mx > 0.18) & (mx < 0.37) & (sat > 0.1) & (sat < 0.42) & (hue >= 168) & (hue < 218)
    frame = ndi.binary_dilation(edge, mask=band, iterations=max(2, int(round(420 / span))))
    frame = ndi.binary_dilation(frame & ~edge, iterations=max(2, int(round(30 / span))))
    # The thin tan line of the boundary also crosses open sea and land: give it whatever lies beside it.
    tan = (hue >= 14) & (hue < 36) & (sat > 0.3) & (sat < 0.62) & (mx > 0.8) & (b > 0.3)
    tan = tan & ~ndi.binary_opening(tan, structure=np.ones((7, 7)))
    sea = water | edge | frame
    if tan.any() and not tan.all():
        near = ndi.distance_transform_edt(tan, return_distances=False, return_indices=True)
        out = out[near[0], near[1]]
        sea = sea | (sea[near[0], near[1]] & tan)
    out[sea] = SEA
    return out


def majority(grid, size=3, passes=1):
    for _ in range(passes):
        best = np.zeros(grid.shape)
        result = grid.copy()
        for cls in np.unique(grid):
            count = ndi.uniform_filter((grid == cls).astype(float), size=size, mode='nearest')
            result = np.where(count > best, cls, result)
            best = np.maximum(best, count)
        grid = result
    return grid


# Maple-like colours: (base, shade, accent)
INK = {
    SEA: ('#8fd3e8', '#7cc4df', '#c8eef5'),
    GRASS: ('#a8d86a', '#8fc458', '#c6e88a'),
    FOREST: ('#6fb85a', '#4f9a4c', '#3f8244'),
    SAND: ('#f0d28a', '#e2ba6c', '#f8e4ae'),
    ROCK: ('#c9a57c', '#a98560', '#8b6a4c'),
    SNOW: ('#f4f8fb', '#d5e6f2', '#a9c9e0'),
    EMBER: ('#e99a6a', '#d0734e', '#f6c06c'),
    VIOLET: ('#b9a4e0', '#9a82cc', '#e6c7f2'),
    ICE: ('#c3d9ec', '#a6c3de', '#e3eff8'),
}
CLIFF = {GRASS: '#9a7350', FOREST: '#86664a', SAND: '#c79a5c', ROCK: '#7d6048', SNOW: '#9fb6c8',
         EMBER: '#9a5640', VIOLET: '#77629e', ICE: '#7f9cb8'}
CLIFF_DARK = '#6b4f3a'
FOAM = '#e8f8fb'
ROAD, ROAD_EDGE = '#fff2c4', '#b98d5a'
ROOF, WALL, DOOR = '#e2604a', '#fff3d6', '#8a5a3c'


def rect_count(rows):
    previous, count = set(), 0
    for row in rows:
        current, x = set(), 0
        for shade, group in groupby(row):
            end = x + sum(1 for _ in group)
            current.add((x, end, shade))
            x = end
        count += len(current - previous)
        previous = current
    return count


def paint(box, seed, detail=1.0, world=False, blue=ICE):
    """Returns a (ROWS,COLS) array of colour strings."""
    rgb = mosaic(box, COLS * 2, ROWS * 2)
    cls2 = classify(rgb, (box[2] - box[0]) / (COLS * 2), blue)
    land2 = cls2 != SEA
    # Simplify the coast: drop specks, fill pinholes, round the outline.
    land2 = ndi.binary_opening(land2, iterations=1) | ndi.binary_closing(land2, iterations=2) & land2
    labels, n = ndi.label(land2)
    if n:
        sizes = ndi.sum(land2, labels, range(1, n + 1))
        land2 = np.isin(labels, [i + 1 for i, s in enumerate(sizes) if s >= (6 if world else 10)])
    cls2 = np.where(land2, np.where(cls2 == SEA, GRASS, cls2), SEA)
    # Vote down to the cell grid; a cell is land when at least half of it is.
    land = land2.reshape(ROWS, 2, COLS, 2).mean((1, 3)) >= 0.5
    cls = np.zeros((ROWS, COLS), dtype=int)
    blocks = cls2.reshape(ROWS, 2, COLS, 2).transpose(0, 2, 1, 3).reshape(ROWS, COLS, 4)
    for r in range(ROWS):
        for c in range(COLS):
            if land[r, c]:
                vals = [v for v in blocks[r, c] if v != SEA]
                cls[r, c] = max(set(vals), key=vals.count) if vals else GRASS
    biome = majority(np.where(land, cls, -1), 5, 2)
    biome = np.where(land & (biome < 0), cls, biome)
    cls = np.where(land, biome, SEA)

    rng = random.Random(seed)
    out = np.empty((ROWS, COLS), dtype=object)
    out[:] = INK[SEA][0]
    # Sea: broad bands and sparse wave dashes.
    for r in range(ROWS):
        if (r // 9) % 2:
            out[r, :] = INK[SEA][1]
    for _ in range(int(26 * detail)):
        r, c = rng.randrange(3, ROWS - 3), rng.randrange(3, COLS - 8)
        if not land[max(0, r - 2):r + 3, max(0, c - 2):c + 8].any():
            out[r, c:c + rng.choice((3, 4, 5))] = INK[SEA][2]
    # Cliff faces below south-facing coasts (the slab the land stands on) and a foam line under them.
    depth = 2 if not world else 1
    cliff = np.zeros_like(land)
    for k in range(1, depth + 1):
        shifted = np.zeros_like(land)
        shifted[k:, :] = land[:-k, :]
        cliff |= shifted & ~land
    src = np.zeros((ROWS, COLS), dtype=int)
    for r in range(ROWS):
        for c in range(COLS):
            if cliff[r, c]:
                k = 1
                while r - k >= 0 and not land[r - k, c]:
                    k += 1
                src[r, c] = cls[r - k, c]
                out[r, c] = CLIFF[src[r, c]] if k == 1 or depth == 1 else CLIFF_DARK
    foam = np.zeros_like(land)
    foam[1:, :] = (cliff | land)[:-1, :]
    foam &= ~land & ~cliff
    out[foam] = FOAM
    # Land base with a lit rim on north coasts and a shaded band before the cliff.
    north = land.copy()
    north[1:, :] &= ~land[:-1, :]
    south = land.copy()
    south[:-1, :] &= ~land[1:, :]
    for r in range(ROWS):
        for c in range(COLS):
            if land[r, c]:
                base, shade, accent = INK[cls[r, c]]
                out[r, c] = accent if north[r, c] and cls[r, c] != FOREST else (shade if south[r, c] else base)
    # Symbols. Each is stamped only where its whole footprint is the right biome.
    def room(r, c, h, w, kinds):
        if r < 1 or c < 1 or r + h >= ROWS or c + w >= COLS:
            return False
        return np.isin(cls[r:r + h + 1, c - 1:c + w + 1], kinds).all() and land[r:r + h + 1, c - 1:c + w + 1].all()

    taken = np.zeros_like(land)

    def stamp(r, c, art, colours):
        h, w = len(art), len(art[0])
        if taken[r:r + h, c:c + w].any():
            return False
        for i, line in enumerate(art):
            for j, ch in enumerate(line):
                if ch != '.':
                    out[r + i, c + j] = colours[ch]
        taken[max(0, r - 1):r + h + 1, max(0, c - 1):c + w + 1] = True
        return True

    step_r, step_c = (5, 9) if not world else (4, 7)
    for r0 in range(2, ROWS - 5, step_r):
        for c0 in range(2, COLS - 8, step_c):
            r, c = r0 + rng.randrange(0, 2), c0 + rng.randrange(0, 4)
            if rng.random() > 0.62 * detail:
                continue
            if room(r, c, 3, 5, [ROCK]):
                stamp(r, c, ['..a..', '.aab.', 'aabbb'], {'a': INK[ROCK][0], 'b': INK[ROCK][2]})
                out[r, c + 2] = '#fff6e0'
            elif room(r, c, 3, 5, [SNOW]):
                stamp(r, c, ['..a..', '.aab.', 'aabbb'], {'a': '#ffffff', 'b': INK[SNOW][2]})
            elif room(r, c, 2, 4, [FOREST]):
                stamp(r, c, ['.aa.', 'aaab'], {'a': INK[FOREST][2], 'b': INK[FOREST][1]})
            elif room(r, c, 1, 4, [SAND]):
                stamp(r, c, ['aaab'], {'a': INK[SAND][2], 'b': INK[SAND][1]})
            elif room(r, c, 2, 3, [EMBER]):
                stamp(r, c, ['.a.', 'aab'], {'a': INK[EMBER][2], 'b': INK[EMBER][1]})
            elif room(r, c, 3, 5, [ICE]):
                stamp(r, c, ['..a..', '.aab.', 'aabbb'], {'a': INK[ICE][2], 'b': INK[ICE][1]})
            elif room(r, c, 2, 3, [VIOLET]):
                stamp(r, c, ['.a.', 'aab'], {'a': INK[VIOLET][2], 'b': INK[VIOLET][1]})
            elif room(r, c, 1, 2, [GRASS]) and rng.random() < 0.5:
                stamp(r, c, ['ab'], {'a': INK[GRASS][2], 'b': INK[GRASS][1]})
    return out, land, cls


HOUSE = ['.rrr.', 'rrrrr', 'wwdww']
CASTLE = ['.r.r.r.', '.wwwww.', 'rrrrrrr', 'wwwdwww']
STATUE = ['.s.', 'sss', '.s.', 'bbb']


def draw_house(out, r, c, big=False):
    art = CASTLE if big else HOUSE
    h, w = len(art), len(art[0])
    r0, c0 = int(round(r)) - h + 1, int(round(c)) - w // 2
    for i, line in enumerate(art):
        for j, ch in enumerate(line):
            rr, cc = r0 + i, c0 + j
            if ch != '.' and 0 <= rr < ROWS and 0 <= cc < COLS:
                out[rr, cc] = {'r': ROOF, 'w': WALL, 'd': DOOR}[ch]


def draw_road(out, land, a, b, dotted=False):
    (c0, r0), (c1, r1) = a, b
    n = int(max(abs(c1 - c0), abs(r1 - r0) * 1.0)) + 1
    for i in range(n + 1):
        if dotted and i % 3 == 2:
            continue
        t = i / n
        c, r = int(round(c0 + (c1 - c0) * t)), int(round(r0 + (r1 - r0) * t))
        if 0 <= r < ROWS and 0 <= c < COLS:
            out[r, c] = ROAD if land[r, c] else '#eaf7fb' if i % 2 == 0 else out[r, c]


def encode(out):
    """rows of chars (chr(48+index)) and palette list, as ctx.geo stores them."""
    colours = sorted(set(out.reshape(-1)))
    assert len(colours) <= 60, len(colours)
    index = {c: i for i, c in enumerate(colours)}
    rows = [''.join(chr(48 + index[v]) for v in row) for row in out]
    return rows, colours


def to_image(rows, palette, pins=(), scale=(CELL_W, CELL_H), tags=()):
    from PIL import ImageDraw, ImageFont
    sx, sy = scale
    im = Image.new('RGB', (round(COLS * sx), round(ROWS * sy)))
    d = ImageDraw.Draw(im)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            d.rectangle([c * sx, r * sy, (c + 1) * sx, (r + 1) * sy], fill=palette[ord(ch) - 48])
    font = ImageFont.truetype('C:/Windows/Fonts/meiryob.ttc', 12)
    for p in pins:
        x, y = p[0] * sx, p[1] * sy
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill='#ffd995', outline='#5a3d20')
    for x, y, text in tags:
        x, y = x * sx, y * sy
        w = d.textlength(text, font=font) + 10
        d.rectangle([x - w / 2, y - 26, x + w / 2, y - 8], fill='#1e3348')
        d.text((x - w / 2 + 5, y - 25), text, fill='#ffffff', font=font)
    return im
