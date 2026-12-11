"""Key Ronova's magenta ChatGPT pose sheet and compile both facings at the idle sprite's scale and floor.

The order-37 sheet (4x2, every cell facing right) is keyed with the 'connected' method of
build_weekly_sheet_poses.py so the crimson and black dress survives.  Each pose is lifted out by its
own connected components and packed side by side into assets/ronova-poses-right-source-v1.png; the
left facing is that atlas mirrored (assets/ronova-poses-left-source-v1.png).  The first cell (the idle
stance) is only the scale reference: the retained idle sprites stay.

Standing poses rest on their own lowest pixel.  The floating pose keeps the lift drawn in the sheet:
its crop runs down to the row's floor and the pivot sits there, so the feet hang above the floor line.
The wings are a separate layer centred on the boss; wingShift records how far each pose moves the
face (the wing root) from the retained idle, in display px for the right facing.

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
from build_weekly_sheet_poses import ASSETS, CORE, EDGE, ROOT, BACKGROUND, SPILL, body_height, key_sheet, sha

IDLE = 'ronova-idle-right-sprites-v1.json'
GRID = (4, 2)
# Sheet order: idle, palm down, arm swept level, fingertip cutting the floor, naming (right hand
# points ahead), both hands open, hands closed, floating (feet off the floor).
CELLS = ['idle', 'palm-down', 'sweep', 'floor-cut', 'point', 'open', 'close', 'float']
POSES = CELLS[1:]
REFERENCE = 'idle'
# Poses whose feet are drawn above the row's floor: the pivot stays on that floor.
AIRBORNE = {'float'}
# The retained idle reserves the golden eyes so the 16-colour grid keeps them.
ACCENT = '#d7a743'
PAD = 4
AUDIT = ROOT / 'evidence/ronova-stygian-pose-audit.json'


def source(side):
    return f'ronova-poses-{side}-source-v1.png'


def skin(rgba):
    """The face and neck (the only bare skin; the gloves are black)."""
    r, g, b, a = (rgba[..., i].astype(int) for i in range(4))
    return (a >= 128) & (r > 200) & (r - b > 25) & (g > 150) & (r - g < 60)


def idle_face():
    art = json.loads((ASSETS / IDLE).read_bytes())
    rgba = np.asarray(Image.open(ASSETS / art['source']).convert('RGBA'))
    x, y, w, h = art['box']
    display = art['profiles']['legacy']['height'] / h
    ys, xs = np.nonzero(skin(rgba))
    return (xs.mean() - (x + art['anchorX'] * w)) * display, (y + h - ys.mean()) * display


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
        face = skin(pixels) & mine
        face[top + (bottom - top) // 2:] = False
        fy, fx = np.nonzero(face)
        cells[pose] = dict(sheetBox=[left, top, right - left, bottom - top], row=index // cols,
                           footSheetX=(int(bx.min()) + int(bx.max()) + 1) / 2, components=len(owner[pose]),
                           faceSheet=[float(fx.mean()), float(fy.mean())],
                           columnLine=[round((index % cols) * width / cols), round((index % cols + 1) * width / cols)])
        crop = np.zeros((bottom - top, right - left, 4), np.uint8)
        crop[mine[top:bottom, left:right]] = pixels[top:bottom, left:right][mine[top:bottom, left:right]]
        crops[pose] = crop
    # The row floor is the lowest sole of the standing poses in that row.
    floors = {r: max(c['sheetBox'][1] + c['sheetBox'][3] for p, c in cells.items() if c['row'] == r and p not in AIRBORNE)
              for r in range(rows)}
    for c in cells.values():
        c['rowFloorGapSheetPx'] = floors[c['row']] - (c['sheetBox'][1] + c['sheetBox'][3])
    idle = body_height(IDLE)
    sheet_body = cells[REFERENCE]['sheetBox'][3]
    scale = idle['bodyDisplayPx'] / sheet_body
    face_x, face_y = idle_face()
    # Pack the seven poses side by side; the left atlas is the exact mirror.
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
        floor = c['sheetBox'][1] + c['sheetBox'][3] + gap
        fx = (c['faceSheet'][0] - c['footSheetX']) * scale
        fy = (floor - c['faceSheet'][1]) * scale
        poses[pose] = dict(sheetBox=c['sheetBox'], components=c['components'], columnLine=c['columnLine'],
                           rowFloorGapSheetPx=c['rowFloorGapSheetPx'], liftDisplayPx=round(gap * scale, 2),
                           right=dict(crop=[x, y0 - PAD, cw, ch], pivot=[int(round(foot)), ch]),
                           left=dict(crop=[atlas_w - x - cw, y0 - PAD, cw, ch], pivot=[int(round(cw - foot)), ch]),
                           height=legacy, scaleError=round(legacy / ((h + gap) * scale) - 1, 5),
                           frontSheetPx=c['sheetBox'][0] + c['sheetBox'][2] - c['footSheetX'],
                           backSheetPx=c['footSheetX'] - c['sheetBox'][0],
                           faceDisplay=[round(fx, 2), round(fy, 2)],
                           wingShift=[int(round(fx - face_x)), int(round(face_y - fy))])
        x += cw
    Image.fromarray(atlas, 'RGBA').save(ASSETS / source('right'), optimize=True)
    Image.fromarray(atlas[:, ::-1].copy(), 'RGBA').save(ASSETS / source('left'), optimize=True)
    audit = dict(sheet=Path(sheet).name, sheetSha256=sha(sheet),
                 sources={side: dict(file=source(side), sha256=sha(ASSETS / source(side))) for side in ('right', 'left')},
                 key=dict(backgroundMagenta=BACKGROUND, spillLimit=SPILL, edgeWidth=EDGE, coreDistance=CORE, **stats),
                 idle=idle, idleFaceDisplay=[round(face_x, 2), round(face_y, 2)],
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
