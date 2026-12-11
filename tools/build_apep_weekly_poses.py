"""Key the order-53 (form 1, dark) and order-54 (form 3, revived) Apep sheets and compile their poses.

Both sheets are 3x3 on magenta.  The first cell of each is the new idle and replaces the old idle art
(`dark`, `prime`); the other eight cells are key poses.  Form 2 (the oasis defence, WP05-WP12) keeps its
heart and seed art.  Every pose of a form is drawn at one scale, chosen so the idle keeps the old idle's
drawn height (dark 216 px = spec.artHeight, prime 248 px); each pose stands on its own lowest pixel and
its pivot is the mass centre of the crawling form-1 body, or the middle of the lowest 3.5 percent band
(the root disc) of form 3.

The order-53 cells face right (head right).  In the order-54 sheet every cell faces the viewer except the
downward strike, which leans left; it is mirrored inside its cell so it leans right-front like the rest of
the attacks, and weekly-apep.lua mirrors it toward the side it strikes.

After WP03 the form-1 body resurfaces at its target: darkSurface is the target range in which the
resurfaced poses stay on screen in both facings.  The form-3 strike is narrower than its hit band, so
weekly-apep.lua draws a vine from the fin tip (primeVine.tip) to the band's far end while the band is
active, in colours taken from the strike pose (primeVine).

With --dark/--prime the sheets are keyed into assets/apep-weekly-<form>-source-v1.png and measured into
evidence/apep-weekly-pose-audit.json.  Without them the retained atlases are checked against the audit
and the sprites are recompiled.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
AUDIT = ROOT / 'evidence/apep-weekly-pose-audit.json'
GRID = (3, 3)
FORMS = {
    'dark': dict(poses=['dark-crawl', 'dark-sweep', 'dark-raise', 'dark-slam', 'dark-dive', 'dark-surface',
                        'dark-threat', 'dark-charge', 'dark-lie'], height=216, mirror=[]),
    'prime': dict(poses=['prime-ready', 'prime-revive', 'prime-spread', 'prime-strike', 'prime-sink',
                         'prime-reach', 'prime-wrap', 'prime-slump', 'prime-fall'], height=248,
                  mirror=['prime-strike']),
}
# Background: pixels within LOOSE of the sheet colour that touch the border, plus every enclosed pocket
# within HOLE (the sheet shows through gaps between leaves).  Neither form has magenta in its design, so
# dark pixels blended with the background (green below BLEND_GREEN, red and blue balanced) are despilled
# like the 2 px rim.  The pale pink buds of form 3 keep their colour (green above BLEND_GREEN).
LOOSE, HOLE, SPECK, SPILL, EDGE, BALANCE, BLEND_GREEN = 60, 70, 24, 12, 2, 60, 100
CENTROID = ['prime-fall']
# The arena keeps the body inside x 168..792 when it resurfaces (WP03) and at 480 otherwise.
RANGE = dict(minX=168, maxX=792)
SCREEN = 960
# The form-1 poses drawn after WP03 resurfaces at its target (either facing).
SURFACE_POSES = ['dark-surface', 'dark-threat', 'dark-sweep']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key_sheet(sheet):
    rgb = np.asarray(Image.open(sheet).convert('RGB')).astype(int)
    border = np.concatenate([rgb[:4].reshape(-1, 3), rgb[-4:].reshape(-1, 3), rgb[:, :4].reshape(-1, 3),
                             rgb[:, -4:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    dist = np.sqrt(((rgb - bg) ** 2).sum(-1))
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    magenta = np.minimum(r, b) - g
    labels, _ = ndimage.label(dist < LOOSE)
    edge = set(np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))) - {0}
    outside = np.isin(labels, sorted(edge))
    pockets = (dist < HOLE) & ~outside
    fg = ~(outside | pockets)
    parts, count = ndimage.label(fg, structure=np.ones((3, 3)))
    sizes = ndimage.sum(fg, parts, range(1, count + 1))
    keep = np.isin(parts, [i + 1 for i, s in enumerate(sizes) if s >= SPECK])
    balanced = np.abs(r - b) < BALANCE
    rim = keep & ndimage.binary_dilation(~keep, structure=np.ones((3, 3)), iterations=EDGE) & balanced
    blend = keep & balanced & (g < BLEND_GREEN) & (magenta > SPILL)
    excess = np.clip(magenta - SPILL, 0, None) * (rim | blend)
    out = rgb.copy()
    out[..., 0] -= excess
    out[..., 2] -= excess
    out = np.clip(out, 0, 255)
    after = np.minimum(out[..., 0], out[..., 2]) - out[..., 1]
    stats = dict(background=[float(v) for v in bg], loose=LOOSE, pocket=HOLE, speck=SPECK, spillLimit=SPILL,
                 edgeWidth=EDGE, blendMaxGreen=BLEND_GREEN, borderBackground=int(outside.sum()),
                 enclosedPockets=int(pockets.sum()), droppedSpecks=int(sum(1 for s in sizes if s < SPECK)),
                 despilledPixels=int((excess > 0).sum()),
                 rimPixelsAboveSpill=int(((after > SPILL) & rim).sum()),
                 opaqueMagentaAbove48=int(((after > 48) & keep & balanced).sum()))
    rgba = np.dstack([out, np.where(keep, 255, 0)]).astype(np.uint8)
    return rgba, keep, stats


def measure_form(form, sheet):
    cfg = FORMS[form]
    rgba, mask, stats = key_sheet(sheet)
    height, width = mask.shape
    cols, rows = GRID
    labels, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    objects = ndimage.find_objects(labels)
    cells = {}
    for i, pose in enumerate(cfg['poses']):
        cx, cy = i % cols, i // cols
        x0, x1 = cx * width / cols, (cx + 1) * width / cols
        y0, y1 = cy * height / rows, (cy + 1) * height / rows
        mine = [j + 1 for j, (sy, sx) in enumerate(objects)
                if y0 <= (sy.start + sy.stop) / 2 < y1 and x0 <= (sx.start + sx.stop) / 2 < x1]
        left = min(objects[j - 1][1].start for j in mine)
        right = max(objects[j - 1][1].stop for j in mine)
        top = min(objects[j - 1][0].start for j in mine)
        bottom = max(objects[j - 1][0].stop for j in mine)
        crop = [max(0, left - EDGE), max(0, top - EDGE)]
        crop += [min(width, right + EDGE) - crop[0], min(height, bottom + EDGE) - crop[1]]
        stray = set(np.unique(labels[crop[1]:crop[1] + crop[3], crop[0]:crop[0] + crop[2]])) - {0} - set(mine)
        if stray:
            raise ValueError(f'{pose} crop overlaps another pose')
        if pose in cfg['mirror']:
            # Mirror the pose inside its own crop (nothing else lies in it).
            x, y, w, h = crop
            own = np.isin(labels[y:y + h, x:x + w], mine)
            block = rgba[y:y + h, x:x + w].copy()
            block[~own, 3] = 0
            rgba[y:y + h, x:x + w] = block[:, ::-1]
            mask[y:y + h, x:x + w] = (block[..., 3] > 0)[:, ::-1]
            left, right = x + (x + w - right), x + (x + w - left)
        cells[pose] = dict(crop=crop, box=[left, top, right - left, bottom - top], parts=len(mine),
                           mirrored=pose in cfg['mirror'])
    name = f'apep-weekly-{form}-source-v1.png'
    Image.fromarray(rgba, 'RGBA').save(ASSETS / name, optimize=True)
    idle = cells[cfg['poses'][0]]
    scale = cfg['height'] / idle['box'][3]
    poses = {}
    for pose, c in cells.items():
        x, y, w, h = c['crop']
        bottom = c['box'][1] + c['box'][3]
        if form == 'dark' or pose in CENTROID:
            # The crawling body plants different claws in every pose: anchor its mass centre so the
            # body does not jump sideways between poses.  The fallen form-3 body has no root disc.
            foot = float(np.nonzero(mask[y:y + h, x:x + w])[1].mean())
        else:
            # Form 3 stands on its root disc: the middle of the lowest 3.5 percent band.
            band = max(2, round(c['box'][3] * .035))
            ys, xs = np.nonzero(mask[bottom - band:bottom, x:x + w])
            foot = (xs.min() + xs.max() + 1) / 2
        pivot = [int(round(foot)), bottom - y]
        px = x + pivot[0]
        front = (c['box'][0] + c['box'][2] - px) * scale
        back = (px - c['box'][0]) * scale
        poses[pose] = dict(crop=c['crop'], pivot=pivot, sourceHeight=c['box'][3], height=round(c['box'][3] * scale),
                           drawHeight=round(c['box'][3] * scale, 3), parts=c['parts'], mirrored=c['mirrored'],
                           screen=dict(top=round(480 - c['box'][3] * scale, 1), right=round(front, 1),
                                       left=round(back, 1)))
    return dict(sheet=Path(sheet).name, sheetSha256=sha(sheet), source=name, sourceSha256=sha(ASSETS / name),
                key=stats, idleHeight=cfg['height'], displayPerSheetPx=scale, poses=poses)


def surface_range(row):
    """Target x range in which every resurfaced form-1 pose stays on screen in both facings."""
    reach = max(max(row['poses'][p]['screen']['left'], row['poses'][p]['screen']['right']) for p in SURFACE_POSES)
    reach = int(np.ceil(reach))
    return dict(poses=SURFACE_POSES, reach=reach, minX=reach, maxX=SCREEN - reach)


def strike_vine(row):
    """Fin tip of the (right-leaning) form-3 strike and colours for the vine that carries it to the hit band."""
    pose = row['poses']['prime-strike']
    x, y, w, h = pose['crop']
    rgba = np.asarray(Image.open(ASSETS / row['source']).convert('RGBA'))[y:y + h, x:x + w]
    alpha = rgba[..., 3] > 0
    cols = np.nonzero(alpha.any(axis=0))[0]
    front = cols.max()
    # The tip: the middle of the opaque rows in the frontmost 6 columns.
    ys = np.nonzero(alpha[:, front - 5:front + 1].any(axis=1))[0]
    tip_y = (ys.min() + ys.max()) / 2
    scale = row['displayPerSheetPx']
    px, py = pose['pivot']
    tip = [round((front + 1 - px) * scale, 1), round((py - tip_y) * scale, 1)]
    # Colours: the most common quantized colours of the pose, sorted by brightness.
    pixels = rgba[alpha][:, :3].astype(int)
    q = (pixels // 24) * 24 + 12
    keys, counts = np.unique(q, axis=0, return_counts=True)
    order = np.argsort(-counts)
    green = [keys[i] for i in order if keys[i][1] > keys[i][0] and keys[i][1] > keys[i][2]]
    luma = lambda c: .299 * c[0] + .587 * c[1] + .114 * c[2]
    dark = sorted(green[:12], key=luma)
    hexs = lambda c: '#%02x%02x%02x' % tuple(int(v) for v in c)
    outline = min((keys[i] for i in order[:40]), key=luma)
    # Leaves: the brightest common yellow-green of the fins.
    leaf = max(green[:30], key=luma)
    return dict(tip=tip, outline=hexs(outline), stem=hexs(dark[1]), leaf=hexs(leaf),
                vein=hexs(dark[len(dark) // 2]), samples=int(alpha.sum()))


def compile_poses(audit):
    for form, row in audit['forms'].items():
        if sha(ASSETS / row['source']) != row['sourceSha256']:
            raise ValueError('Atlas differs from audited input: ' + row['source'])
        for pose, p in row['poses'].items():
            subprocess.run([sys.executable, str(ROOT / 'compile_boss_assets.py'), '--source', row['source'],
                            '--output', f'apep-weekly-{pose}-sprites-v1.json', '--height', str(p['height']),
                            '--crop', *map(str, p['crop']), '--pivot', *map(str, p['pivot'])],
                           cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dark', type=Path, help='order-53 sheet (form 1); re-keys and re-measures')
    p.add_argument('--prime', type=Path, help='order-54 sheet (form 3); re-keys and re-measures')
    a = p.parse_args()
    if a.dark or a.prime:
        if not (a.dark and a.prime):
            p.error('give both sheets to re-measure')
        audit = dict(range=RANGE, forms={'dark': measure_form('dark', a.dark), 'prime': measure_form('prime', a.prime)})
        audit['darkSurface'] = surface_range(audit['forms']['dark'])
        audit['primeVine'] = strike_vine(audit['forms']['prime'])
        AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    audit = json.loads(AUDIT.read_text(encoding='utf8'))
    compile_poses(audit)
    for form, row in audit['forms'].items():
        print(form, row['key'], round(row['displayPerSheetPx'], 5))
    print('darkSurface', audit['darkSurface'])
    print('primeVine', audit['primeVine'])


if __name__ == '__main__':
    main()
