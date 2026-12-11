"""Key Ronova's magenta ChatGPT pose sheet and compile both facings at the shared human height.

The order-47 sheet (3x3, every cell facing right, the red wings drawn on the back in every cell) is keyed
with the 'connected' method of build_weekly_sheet_poses.py so the crimson and black dress survives.  Its
first cell is the new idle, the reference drawing of the redrawn (about six heads tall) Ronova; it
replaces the old idle sprites (ronova-idle-*-sprites-v1.json are recompiled from this sheet).  Each pose
is lifted out by its own connected components and packed side by side into
assets/ronova-poses-right-source-v1.png; the left facing is that atlas mirrored
(assets/ronova-poses-left-source-v1.png).

The scale reference is the human height of the weekly Childe and Signora (2026-12-12 redraw brief): the
idle cell, from the top of the wings and hair curl to the sole, is drawn TARGET_PX tall.  Every pose
stands on its own lowest pixel, except the float pose, which keeps the lift drawn in the sheet (its crop
runs down to the row's floor, the lowest sole of the other two poses in that row).  The wings are part of every drawing, so the separate rear wing layer is no longer drawn.

With --sheet the sheet is keyed again and every crop, floor pivot and height is measured into
evidence/ronova-stygian-pose-audit.json.  Without it the atlases are checked against that audit and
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

# Weekly Childe (bow-ready, 112 px) and Signora (frost-ready, 120 px) are the human reference; Ronova's
# idle, wings and hair curl included, matches the taller of the two.
TARGET_PX = 120
REFERENCE_HEIGHTS = {'childe-weekly-bow-ready-sprites-v1.json': 112, 'signora-weekly-frost-ready-sprites-v1.json': 120}
GRID = (3, 3)
# Sheet order: idle (hands folded), palm down, arm swept level, fingertip cutting the floor, naming
# (right hand points ahead), both arms open, hands closed, floating (toes pointed), one knee down.
CELLS = ['idle', 'palm-down', 'sweep', 'floor-cut', 'point', 'open', 'close', 'float', 'kneel']
POSES = CELLS
REFERENCE = 'idle'
# Poses whose feet are drawn above the row's floor: the pivot stays on that floor.
AIRBORNE = {'float'}
# Reserve the golden eyes so the 16-colour grid keeps them.
ACCENT = '#d7a743'
PAD = 4
AUDIT = ROOT / 'evidence/ronova-stygian-pose-audit.json'


def source(side):
    return f'ronova-poses-{side}-source-v1.png'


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
        owner.setdefault(CELLS[cy * cols + cx], []).append(i + 1)
    if set(owner) != set(CELLS):
        raise ValueError(f'cells without art: {sorted(set(CELLS) - set(owner))}')
    pixels = np.asarray(keyed)
    cells, crops = {}, {}
    for index, pose in enumerate(CELLS):
        mine = np.isin(labels, owner[pose])
        ys, xs = np.nonzero(mine)
        top, bottom, left, right = int(ys.min()), int(ys.max() + 1), int(xs.min()), int(xs.max() + 1)
        # Support: midpoint of the opaque pixels in the lowest 3.5 percent of the figure.
        band = max(2, round((bottom - top) * .035))
        bx = np.nonzero(mine[bottom - band:bottom].any(0))[0]
        cells[pose] = dict(sheetBox=[left, top, right - left, bottom - top], row=index // cols,
                           footSheetX=(int(bx.min()) + int(bx.max()) + 1) / 2, components=len(owner[pose]),
                           columnLine=[round((index % cols) * width / cols), round((index % cols + 1) * width / cols)])
        crop = np.zeros((bottom - top, right - left, 4), np.uint8)
        crop[mine[top:bottom, left:right]] = pixels[top:bottom, left:right][mine[top:bottom, left:right]]
        crops[pose] = crop
    floors = {r: max(c['sheetBox'][1] + c['sheetBox'][3] for p, c in cells.items() if c['row'] == r and p not in AIRBORNE)
              for r in range(rows)}
    for c in cells.values():
        c['rowFloorGapSheetPx'] = floors[c['row']] - (c['sheetBox'][1] + c['sheetBox'][3])
    sheet_body = cells[REFERENCE]['sheetBox'][3]
    scale = TARGET_PX / sheet_body
    # Pack the nine poses side by side; the left atlas is the exact mirror.
    lift = {p: cells[p]['rowFloorGapSheetPx'] if p in AIRBORNE else 0 for p in POSES}
    atlas_h = max(crops[p].shape[0] + lift[p] for p in POSES) + 2 * PAD
    atlas_w = sum(crops[p].shape[1] + 2 * PAD for p in POSES)
    atlas = np.zeros((atlas_h, atlas_w, 4), np.uint8)
    poses, x = {}, 0
    for pose in POSES:
        h, w = crops[pose].shape[:2]
        gap = lift[pose]
        y0 = atlas_h - PAD - gap - h
        atlas[y0:y0 + h, x + PAD:x + PAD + w] = crops[pose]
        c = cells[pose]
        foot = c['footSheetX'] - c['sheetBox'][0] + PAD
        cw, ch = w + 2 * PAD, h + gap + PAD
        legacy = round((h + gap) * scale)
        poses[pose] = dict(sheetBox=c['sheetBox'], components=c['components'], columnLine=c['columnLine'],
                           rowFloorGapSheetPx=c['rowFloorGapSheetPx'], liftDisplayPx=round(gap * scale, 2),
                           right=dict(crop=[x, y0 - PAD, cw, ch], pivot=[int(round(foot)), ch]),
                           left=dict(crop=[atlas_w - x - cw, y0 - PAD, cw, ch], pivot=[int(round(cw - foot)), ch]),
                           height=legacy, scaleError=round(legacy / ((h + gap) * scale) - 1, 5),
                           frontDisplayPx=round((c['sheetBox'][0] + c['sheetBox'][2] - c['footSheetX']) * scale, 2),
                           backDisplayPx=round((c['footSheetX'] - c['sheetBox'][0]) * scale, 2))
        x += cw
    Image.fromarray(atlas, 'RGBA').save(ASSETS / source('right'), optimize=True)
    Image.fromarray(atlas[:, ::-1].copy(), 'RGBA').save(ASSETS / source('left'), optimize=True)
    audit = dict(sheet=Path(sheet).name, sheetSha256=sha(sheet),
                 sources={side: dict(file=source(side), sha256=sha(ASSETS / source(side))) for side in ('right', 'left')},
                 key=dict(backgroundMagenta=BACKGROUND, spillLimit=SPILL, edgeWidth=EDGE, coreDistance=CORE, **stats),
                 targetPx=TARGET_PX, humanReference=REFERENCE_HEIGHTS,
                 referencePose=REFERENCE, referenceSheetBox=cells[REFERENCE]['sheetBox'],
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
                            '--output', f'ronova-{pose}-{side}-sprites-v1.json', '--height', str(row['height']),
                            '--crop', *map(str, row[side]['crop']), '--pivot', *map(str, row[side]['pivot']),
                            '--accent-color', ACCENT], cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sheet', type=Path, help='original magenta sheet; re-keys and re-measures')
    a = p.parse_args()
    if a.sheet:
        audit = measure(a.sheet)
        print(json.dumps({k: audit[k] for k in ('key', 'sheetRowFloors', 'displayPerSheetPx')}, indent=1))
    compile_poses()


if __name__ == '__main__':
    main()
