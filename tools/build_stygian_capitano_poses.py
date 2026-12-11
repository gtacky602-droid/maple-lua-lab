"""Key the Capitano's magenta ChatGPT ice-sword sheet and compile both facings at the shared human height.

The order-46 sheet (3x3, every cell facing right, the ice sword drawn in every cell, the coat worn in
every cell) is keyed with the 'connected' method of build_weekly_sheet_poses.py.  Its first cell is the
new idle, the reference drawing of the redrawn (about six heads tall) Capitano; it replaces the old
low-proportion coat/battle/strike drawings in every scene (entrance, cards, phase change, defeat).
Each pose is lifted out by its own connected components and packed side by side into
assets/capitano-poses-right-source-v1.png; the left facing is that atlas mirrored
(assets/capitano-poses-left-source-v1.png).

The scale reference is the human height of the weekly Childe and Signora (2026-12-12 redraw brief):
the idle cell's body, crest to sole without the sword, is drawn TARGET_BODY_PX tall.  The sword is the
light ice-blue pixels of the cell grown by SWORD_GROW px (its dark outline); everything else is the
body.  Each pose stands on its own lowest body pixel.  Sword pixels below that floor line (a planted
blade) are cleared, so the floor covers them; the audit counts them.  The horizontal anchor is the
middle of the body pixels in the lowest 3.5 percent of the figure, except for the dash, whose only low
pixels are the rear foot: there the body's own horizontal middle is the anchor.

The audit also records each blade (the two ends of the ice pixels along their main axis, tip = the end
farther from the body) in display px from the floor pivot of the right facing, so the view can put the
blade's white core and the guard's glow on the drawn sword.

With --sheet the sheet is keyed again and every crop, floor pivot and height is measured into
evidence/capitano-stygian-pose-audit.json.  Without it the atlases are checked against that audit and
the sprites are recompiled.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_weekly_sheet_poses import ASSETS, CORE, EDGE, ROOT, BACKGROUND, SPILL, key_sheet, sha

# Weekly Childe (bow-ready, 112 px) and Signora (frost-ready, 120 px) are the human reference; the
# Capitano's idle, crest included, matches the taller of the two.
TARGET_BODY_PX = 120
REFERENCE_HEIGHTS = {'childe-weekly-bow-ready-sprites-v1.json': 112, 'signora-weekly-frost-ready-sprites-v1.json': 120}
GRID = (3, 3)
# Sheet order: idle (blade low behind), cleave (swung down to the front), upswing (blade up and
# forward), low dash (blade trailing), plant (crouched, blade point down), raise (blade overhead),
# upright (the black-steel stance, blade held vertical), level (the final flash, blade straight ahead),
# stagger (one knee down, blade planted).
POSES = ['idle', 'cleave', 'upswing', 'dash', 'plant', 'raise', 'upright', 'level', 'stagger']
REFERENCE = 'idle'
# The dash's lowest pixels are one trailing foot: anchor on the body's middle instead.
BODY_MIDDLE = {'dash'}
SWORD_GROW = 12
PAD = 4
AUDIT = ROOT / 'evidence/capitano-stygian-pose-audit.json'


def source(side):
    return f'capitano-poses-{side}-source-v1.png'


def ice(rgba):
    r, g, b, a = (rgba[..., i].astype(int) for i in range(4))
    return (a >= 128) & (b > 180) & (g > 150) & (b - r > 30)


def blade_ends(sword, body):
    """The two ends of the ice pixels along their main axis; the tip is the end farther from the body."""
    ys, xs = np.nonzero(sword)
    pts = np.stack([xs, ys], 1).astype(float)
    mid = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - mid, full_matrices=False)
    axis = vt[0]
    proj = (pts - mid) @ axis
    a, b = pts[proj.argmin()], pts[proj.argmax()]
    by, bx = np.nonzero(body)
    centre = np.array([bx.mean(), by.mean()])
    if np.hypot(*(a - centre)) > np.hypot(*(b - centre)):
        a, b = b, a
    return a, b


def accent(pixels, sword):
    """The most common ice colour, reserved so the 16-colour grid keeps the blade."""
    rgb = pixels[sword][:, :3]
    values, counts = np.unique(rgb, axis=0, return_counts=True)
    r, g, b = values[counts.argmax()]
    return f'#{r:02x}{g:02x}{b:02x}'


def measure(sheet):
    keyed, mask, stats = key_sheet(sheet, 'connected')
    height, width = mask.shape
    cols, rows = GRID
    labels, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    objects = ndimage.find_objects(labels)
    owner = {}
    for i, (sy, sx) in enumerate(objects):
        cx = int((sx.start + sx.stop) / 2 * cols // width)
        cy = int((sy.start + sy.stop) / 2 * rows // height)
        owner.setdefault(POSES[cy * cols + cx], []).append(i + 1)
    if set(owner) != set(POSES):
        raise ValueError(f'cells without art: {sorted(set(POSES) - set(owner))}')
    pixels = np.asarray(keyed).copy()
    blue = ice(pixels)
    cells, crops = {}, {}
    for index, pose in enumerate(POSES):
        mine = np.isin(labels, owner[pose])
        sword = mine & blue
        body = mine & ~ndimage.binary_dilation(sword, iterations=SWORD_GROW)
        by, bx = np.nonzero(body)
        sole = int(by.max() + 1)
        below = mine.copy()
        below[:sole] = False
        trimmed = int(below.sum())
        mine &= ~below
        sword &= ~below
        ys, xs = np.nonzero(mine)
        top, left, right = int(ys.min()), int(xs.min()), int(xs.max() + 1)
        if pose in BODY_MIDDLE:
            foot = (int(bx.min()) + int(bx.max()) + 1) / 2
        else:
            band = max(2, round((sole - top) * .035))
            fx = np.nonzero(body[sole - band:sole].any(0))[0]
            foot = (int(fx.min()) + int(fx.max()) + 1) / 2
        base, tip = blade_ends(sword, body)
        cells[pose] = dict(sheetBox=[left, top, right - left, sole - top], row=index // cols, sole=sole,
                           bodyTop=int(by.min()), bodyX=[int(bx.min()), int(bx.max() + 1)],
                           footSheetX=foot, components=len(owner[pose]), trimmedBelowSole=trimmed,
                           swordPixels=int(sword.sum()), bladeSheet=dict(base=base.tolist(), tip=tip.tolist()),
                           swordBox=[int(np.nonzero(sword.any(0))[0].min()), int(np.nonzero(sword.any(1))[0].min()),
                                     int(np.nonzero(sword.any(0))[0].max() + 1), int(np.nonzero(sword.any(1))[0].max() + 1)],
                           columnLine=[round((index % cols) * width / cols), round((index % cols + 1) * width / cols)])
        crop = np.zeros((sole - top, right - left, 4), np.uint8)
        part = mine[top:sole, left:right]
        crop[part] = pixels[top:sole, left:right][part]
        crops[pose] = crop
    floors = {r: max(c['sole'] for c in cells.values() if c['row'] == r) for r in range(rows)}
    for c in cells.values():
        c['rowFloorGapSheetPx'] = floors[c['row']] - c['sole']
    ref = cells[REFERENCE]
    sheet_body = ref['sole'] - ref['bodyTop']
    scale = TARGET_BODY_PX / sheet_body
    atlas_h = max(crops[p].shape[0] for p in POSES) + 2 * PAD
    atlas_w = sum(crops[p].shape[1] + 2 * PAD for p in POSES)
    atlas = np.zeros((atlas_h, atlas_w, 4), np.uint8)
    poses, x = {}, 0

    def display(c, point):
        return [round((point[0] - c['footSheetX']) * scale, 2), round((c['sole'] - point[1]) * scale, 2)]

    for pose in POSES:
        h, w = crops[pose].shape[:2]
        y0 = atlas_h - PAD - h
        atlas[y0:y0 + h, x + PAD:x + PAD + w] = crops[pose]
        c = cells[pose]
        foot = c['footSheetX'] - c['sheetBox'][0] + PAD
        cw, ch = w + 2 * PAD, h + PAD
        legacy = round(h * scale)
        sx0, sy0, sx1, sy1 = c['swordBox']
        poses[pose] = dict(sheetBox=c['sheetBox'], sole=c['sole'], components=c['components'], columnLine=c['columnLine'],
                           rowFloorGapSheetPx=c['rowFloorGapSheetPx'], trimmedBelowSole=c['trimmedBelowSole'],
                           anchor='body middle' if pose in BODY_MIDDLE else 'lowest 3.5 percent of the body',
                           right=dict(crop=[x, y0 - PAD, cw, ch], pivot=[int(round(foot)), ch]),
                           left=dict(crop=[atlas_w - x - cw, y0 - PAD, cw, ch], pivot=[int(round(cw - foot)), ch]),
                           height=legacy, scaleError=round(legacy / (h * scale) - 1, 5),
                           frontDisplayPx=round((c['sheetBox'][0] + c['sheetBox'][2] - c['footSheetX']) * scale, 2),
                           backDisplayPx=round((c['footSheetX'] - c['sheetBox'][0]) * scale, 2),
                           bodyHeightDisplayPx=round((c['sole'] - c['bodyTop']) * scale, 2),
                           swordPixels=c['swordPixels'],
                           swordDisplay=dict(front=round((sx1 - c['footSheetX']) * scale, 2),
                                             back=round((c['footSheetX'] - sx0) * scale, 2),
                                             top=round((c['sole'] - sy0) * scale, 2),
                                             bottom=round((c['sole'] - sy1) * scale, 2)),
                           bladeDisplay=dict(base=display(c, c['bladeSheet']['base']), tip=display(c, c['bladeSheet']['tip'])))
        x += cw
    Image.fromarray(atlas, 'RGBA').save(ASSETS / source('right'), optimize=True)
    Image.fromarray(atlas[:, ::-1].copy(), 'RGBA').save(ASSETS / source('left'), optimize=True)
    every_sword = np.zeros_like(blue)
    for pose in POSES:
        every_sword |= np.isin(labels, owner[pose]) & blue
    audit = dict(sheet=Path(sheet).name, sheetSha256=sha(sheet),
                 sources={side: dict(file=source(side), sha256=sha(ASSETS / source(side))) for side in ('right', 'left')},
                 key=dict(backgroundMagenta=BACKGROUND, spillLimit=SPILL, edgeWidth=EDGE, coreDistance=CORE, **stats),
                 swordGrowPx=SWORD_GROW, accentColor=accent(pixels, every_sword),
                 targetBodyPx=TARGET_BODY_PX, humanReference=REFERENCE_HEIGHTS, referencePose=REFERENCE, referenceSheetBodyPx=sheet_body,
                 sheetRowFloors={str(k): v for k, v in floors.items()}, displayPerSheetPx=scale, poses=poses)
    AUDIT.parent.mkdir(exist_ok=True)
    AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    return audit


def compile_poses():
    audit = json.loads(AUDIT.read_text(encoding='utf8'))
    for side, row in audit['sources'].items():
        if sha(ASSETS / row['file']) != row['sha256']:
            raise ValueError('Atlas differs from audited input: ' + row['file'])
    for pose, row in audit['poses'].items():
        for side in ('right', 'left'):
            subprocess.run([sys.executable, str(ROOT / 'compile_boss_assets.py'), '--source', source(side),
                            '--output', f'capitano-{pose}-{side}-sprites-v1.json', '--height', str(row['height']),
                            '--crop', *map(str, row[side]['crop']), '--pivot', *map(str, row[side]['pivot']),
                            '--accent-color', audit['accentColor']], cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sheet', type=Path, help='original magenta sheet; re-keys and re-measures')
    a = p.parse_args()
    if a.sheet:
        audit = measure(a.sheet)
        print(json.dumps({k: audit[k] for k in ('key', 'sheetRowFloors', 'displayPerSheetPx', 'accentColor')}, indent=1))
    compile_poses()


if __name__ == '__main__':
    main()
