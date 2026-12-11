"""Key Rerir's magenta ChatGPT pose sheet and compile both facings at the idle sprite's scale and floor.

The order-36 sheet (4x2, every cell facing right) is keyed with the 'connected' method of
build_weekly_sheet_poses.py so the crimson cloak and pink claws survive.  The long spear of cell 6
runs past the column line into the slam cell, so each pose is lifted out by its own connected
components and packed side by side into assets/rerir-poses-right-source-v1.png; the left facing is
that atlas mirrored (assets/rerir-poses-left-source-v1.png).  The first cell (the idle stance) is
only the scale reference: the retained idle sprites stay.

With --sheet the sheet is keyed again and every crop, floor pivot and height is measured into
evidence/rerir-stygian-pose-audit.json.  Without it the atlases are checked against that audit and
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
from build_weekly_sheet_poses import ASSETS, CORE, EDGE, ROOT, BACKGROUND, SPILL, body_height, key_sheet, sha

IDLE = 'rerir-idle-right-sprites-v1.json'
GRID = (4, 2)
# Sheet order: idle, claw raised, claw swept down, kick, low rush, spear thrust, ground punch, orb hand.
CELLS = ['idle', 'claw-raise', 'claw-strike', 'kick', 'lunge', 'spear', 'slam', 'orb']
POSES = CELLS[1:]
REFERENCE = 'idle'
# The idle reserves the claw pink so the 16-colour grid keeps it.
ACCENT = '#eb527f'
PAD = 4
# The low rush leaps off its rear foot: the lowest 3.5 percent holds only that shoe, so the support is
# the span of both shoes (the lowest 20 percent).
SUPPORT_BAND = {'lunge': .2}
AUDIT = ROOT / 'evidence/rerir-stygian-pose-audit.json'


def source(side):
    return f'rerir-poses-{side}-source-v1.png'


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
        band = max(2, round((bottom - top) * SUPPORT_BAND.get(pose, .035)))
        bx = np.nonzero(mine[bottom - band:bottom].any(0))[0]
        cells[pose] = dict(sheetBox=[left, top, right - left, bottom - top], row=index // cols,
                           supportBand=SUPPORT_BAND.get(pose, .035), footSheetX=(int(bx.min()) + int(bx.max()) + 1) / 2, components=len(owner[pose]),
                           columnLine=[round((index % cols) * width / cols), round((index % cols + 1) * width / cols)])
        crop = np.zeros((bottom - top, right - left, 4), np.uint8)
        crop[mine[top:bottom, left:right]] = pixels[top:bottom, left:right][mine[top:bottom, left:right]]
        crops[pose] = crop
    # Each pose stands on its own lowest pixel (the sheet rows differ by at most a few px).
    floors = {r: max(c['sheetBox'][1] + c['sheetBox'][3] for c in cells.values() if c['row'] == r) for r in range(rows)}
    for c in cells.values():
        c['rowFloorGapSheetPx'] = floors[c['row']] - (c['sheetBox'][1] + c['sheetBox'][3])
    idle = body_height(IDLE)
    sheet_body = cells[REFERENCE]['sheetBox'][3]
    scale = idle['bodyDisplayPx'] / sheet_body
    # Pack the seven poses side by side; the left atlas is the exact mirror.
    atlas_h = max(crops[p].shape[0] for p in POSES) + 2 * PAD
    atlas_w = sum(crops[p].shape[1] + 2 * PAD for p in POSES)
    atlas = np.zeros((atlas_h, atlas_w, 4), np.uint8)
    poses, x = {}, 0
    for pose in POSES:
        h, w = crops[pose].shape[:2]
        y0 = atlas_h - PAD - h
        atlas[y0:y0 + h, x + PAD:x + PAD + w] = crops[pose]
        c = cells[pose]
        foot = c['footSheetX'] - c['sheetBox'][0] + PAD
        cw, ch = w + 2 * PAD, h + PAD
        legacy = round(h * scale)
        poses[pose] = dict(sheetBox=c['sheetBox'], supportBand=c['supportBand'], components=c['components'], columnLine=c['columnLine'],
                           rowFloorGapSheetPx=c['rowFloorGapSheetPx'],
                           right=dict(crop=[x, y0 - PAD, cw, ch], pivot=[int(round(foot)), ch]),
                           left=dict(crop=[atlas_w - x - cw, y0 - PAD, cw, ch], pivot=[int(round(cw - foot)), ch]),
                           height=legacy, scaleError=round(legacy / (h * scale) - 1, 5),
                           frontSheetPx=c['sheetBox'][0] + c['sheetBox'][2] - c['footSheetX'],
                           backSheetPx=c['footSheetX'] - c['sheetBox'][0])
        x += cw
    Image.fromarray(atlas, 'RGBA').save(ASSETS / source('right'), optimize=True)
    Image.fromarray(atlas[:, ::-1].copy(), 'RGBA').save(ASSETS / source('left'), optimize=True)
    audit = dict(sheet=Path(sheet).name, sheetSha256=sha(sheet),
                 sources={side: dict(file=source(side), sha256=sha(ASSETS / source(side))) for side in ('right', 'left')},
                 key=dict(backgroundMagenta=BACKGROUND, spillLimit=SPILL, edgeWidth=EDGE, coreDistance=CORE, **stats),
                 idle=idle, referencePose=REFERENCE, referenceSheetBox=cells[REFERENCE]['sheetBox'],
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
                            '--output', f'rerir-{pose}-{side}-sprites-v1.json', '--height', str(row['height']),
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
