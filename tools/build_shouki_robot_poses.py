"""Key the order-52 robot sheet of 正機の神 (3x3, magenta) and compile the P1 upper body and the P2 poses.

The first cell (hovering idle) replaces both the old giant upper body (P1, `upper`) and the old full body
(`full`); the other eight cells are the P2 key poses.  Every pose is scaled from the chest core:

* P2: one scale for all nine poses, chosen so the hovering idle's chest core, with its lowest tip on the
  floor, sits on the terminal aim point (coreLift px above the floor, the same point the WN14 shot and the
  core ring use).  Each pose stands on its own lowest pixel; its pivot is the core column.
* P1: the hovering idle cut at the row that lands on the floor, drawn about twice as large, so the upper
  pair of hands lies where the giant arms of WN01/WN02 start (x = 480 +- 285) and the core sits on the
  same aim point.  The legs below the floor are not drawn (the machine stands behind the arena floor).

With --sheet the sheet is keyed into assets/shouki-weekly-robot-source-v1.png and measured into
evidence/shouki-weekly-pose-audit.json.  Without it the retained atlas is checked against the audit and the
sprites are recompiled.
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
SOURCE = 'shouki-weekly-robot-source-v1.png'
AUDIT = ROOT / 'evidence/shouki-weekly-pose-audit.json'
# Terminal aim point: 1160*113/723 px above floorY (weekly-shouki.lua aimPoint, unchanged).
CORE_LIFT = 1160 * 113 / 723
FLOOR_Y = 480
GRID = (3, 3)
POSES = ['robot-hover', 'robot-lift', 'robot-stomp', 'robot-palms', 'robot-raise', 'robot-slam', 'robot-spread',
         'robot-kneel', 'robot-rise']
# Approximate chest-core centres read from the sheet (sheet px); refined to the centroid of the bright
# violet core pixels within CORE_RADIUS.
CORE_GUESS = {'robot-hover': (220, 152), 'robot-lift': (658, 146), 'robot-stomp': (1091, 235),
              'robot-palms': (221, 555), 'robot-raise': (661, 550), 'robot-slam': (1096, 618),
              'robot-spread': (220, 935), 'robot-kneel': (656, 1047), 'robot-rise': (1094, 1022)}
CORE_RADIUS = 11
# Upper pair of hands of the hovering idle (palm centres, sheet px): the giant arms start there in P1.
UPPER_HANDS = ((77, 137), (362, 137))
LOWER_HANDS = ((92, 235), (345, 235))
GIANT_ARM_HOME = dict(x=285, y=FLOOR_Y - 270)
P1_HAND_TARGETS = (347, 613)
P1_TARGET_SCALE = (GIANT_ARM_HOME['x'] / ((UPPER_HANDS[1][0] - UPPER_HANDS[0][0]) / 2))
# WN12 runs the body between x 132 and 828 with the slam pose; its reaching hand must stay on screen.
SLAM_RANGE = dict(minX=132, maxX=828, margin=2)
# Background keying: pixels within LOOSE of the sheet colour that touch the sheet border, plus enclosed
# gaps (between arms and rings) of at least HOLE_MIN px within TIGHT.  The violet trim and the core lie
# farther than TIGHT from the background; the sheet's own noise stays within about 20.
LOOSE, TIGHT, HOLE_MIN, SPECK, SPILL, EDGE, BALANCE = 60, 34, 60, 24, 12, 2, 60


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
    gaps, count = ndimage.label((dist < TIGHT) & ~outside)
    sizes = ndimage.sum(np.ones_like(dist), gaps, range(1, count + 1))
    holes = np.isin(gaps, [i + 1 for i, s in enumerate(sizes) if s >= HOLE_MIN])
    fg = ~(outside | holes)
    parts, count = ndimage.label(fg, structure=np.ones((3, 3)))
    sizes = ndimage.sum(fg, parts, range(1, count + 1))
    keep = np.isin(parts, [i + 1 for i, s in enumerate(sizes) if s >= SPECK])
    near = keep & ndimage.binary_dilation(~keep, structure=np.ones((3, 3)), iterations=EDGE)
    near &= np.abs(r - b) < BALANCE
    excess = np.clip(magenta - SPILL, 0, None) * near
    out = rgb.copy()
    out[..., 0] -= excess
    out[..., 2] -= excess
    out = np.clip(out, 0, 255)
    after = np.minimum(out[..., 0], out[..., 2]) - out[..., 1]
    stats = dict(background=[float(v) for v in bg], loose=LOOSE, tight=TIGHT, holeMin=HOLE_MIN, speck=SPECK,
                 spillLimit=SPILL, edgeWidth=EDGE, borderBackground=int(outside.sum()),
                 enclosedGaps=int(holes.sum()), droppedSpecks=int(sum(1 for s in sizes if s < SPECK)),
                 despilledEdgePixels=int((excess > 0).sum()),
                 edgePixelsAboveSpill=int(((after > SPILL) & near).sum()))
    rgba = np.dstack([out, np.where(keep, 255, 0)]).astype(np.uint8)
    return Image.fromarray(rgba, 'RGBA'), keep, stats


def core_of(rgba, guess):
    x0, y0 = guess
    r, g, b, a = (rgba[y0 - CORE_RADIUS:y0 + CORE_RADIUS + 1, x0 - CORE_RADIUS:x0 + CORE_RADIUS + 1, i].astype(int)
                  for i in range(4))
    yy, xx = np.mgrid[-CORE_RADIUS:CORE_RADIUS + 1, -CORE_RADIUS:CORE_RADIUS + 1]
    glow = (a >= 128) & (r > 150) & (b > 190) & (g > 90) & (b > g + 40) & (xx ** 2 + yy ** 2 <= CORE_RADIUS ** 2)
    if glow.sum() < 12:
        raise ValueError(f'no core near {guess}')
    return float(x0 + xx[glow].mean()), float(y0 + yy[glow].mean()), int(glow.sum())


def measure(sheet):
    keyed, mask, stats = key_sheet(sheet)
    keyed.save(ASSETS / SOURCE, optimize=True)
    rgba = np.asarray(keyed)
    height, width = mask.shape
    cols, rows = GRID
    labels, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    objects = ndimage.find_objects(labels)
    cells = {}
    for i, pose in enumerate(POSES):
        cx, cy = i % cols, i // cols
        x0, x1 = cx * width / cols, (cx + 1) * width / cols
        y0, y1 = cy * height / rows, (cy + 1) * height / rows
        mine = [j + 1 for j, (sy, sx) in enumerate(objects)
                if y0 <= (sy.start + sy.stop) / 2 < y1 and x0 <= (sx.start + sx.stop) / 2 < x1]
        left = min(objects[j - 1][1].start for j in mine)
        right = max(objects[j - 1][1].stop for j in mine)
        top = min(objects[j - 1][0].start for j in mine)
        bottom = max(objects[j - 1][0].stop for j in mine)
        crop = [max(0, left - EDGE), max(0, top - EDGE), 0, 0]
        crop[2] = min(width, right + EDGE) - crop[0]
        crop[3] = min(height, bottom + EDGE) - crop[1]
        stray = set(np.unique(labels[crop[1]:crop[1] + crop[3], crop[0]:crop[0] + crop[2]])) - {0} - set(mine)
        if stray:
            raise ValueError(f'{pose} crop overlaps another pose')
        core = core_of(rgba, CORE_GUESS[pose])
        cells[pose] = dict(crop=crop, box=[left, top, right - left, bottom - top], parts=len(mine),
                           core=[round(core[0], 2), round(core[1], 2)], corePixels=core[2], sole=bottom)
    hover = cells['robot-hover']
    full_scale = CORE_LIFT / (hover['sole'] - hover['core'][1])
    # P1: cut the hovering idle where the floor lands at about P1_TARGET_SCALE.
    cut = round(hover['core'][1] + CORE_LIFT / P1_TARGET_SCALE)
    upper_scale = CORE_LIFT / (cut - hover['core'][1])
    hx = round(hover['core'][0])
    upper_crop = [hover['crop'][0], hover['crop'][1], hover['crop'][2], cut - hover['crop'][1]]
    upper_box_h = cut - hover['box'][1]
    upper = dict(crop=upper_crop, pivot=[hx - upper_crop[0], cut - upper_crop[1]], cutRow=cut,
                 targetScale=P1_TARGET_SCALE, scale=upper_scale, sourceHeight=upper_box_h,
                 artHeight=round(upper_box_h * upper_scale, 3), legacyHeight=upper_box_h,
                 chestSourceY=round(hover['core'][1]),
                 hiddenBelowFloorRows=hover['sole'] - cut)
    # Where the art's features land on screen with the core column at x 480.
    def p1(point):
        return [round(480 + (point[0] - hover['core'][0]) * upper_scale, 1),
                round(FLOOR_Y - (cut - point[1]) * upper_scale, 1)]
    upper['screen'] = dict(
        top=round(FLOOR_Y - upper_box_h * upper_scale, 1),
        left=round(480 - (hx - hover['box'][0]) * upper_scale, 1),
        right=round(480 + (hover['box'][0] + hover['box'][2] - hx) * upper_scale, 1),
        core=p1(hover['core']), coreAim=[480, round(FLOOR_Y - CORE_LIFT, 3)],
        upperHands=[p1(h) for h in UPPER_HANDS], giantArmShoulders=[[480 - GIANT_ARM_HOME['x'], GIANT_ARM_HOME['y']],
                                                                   [480 + GIANT_ARM_HOME['x'], GIANT_ARM_HOME['y']]],
        lowerHands=[p1(h) for h in LOWER_HANDS], handTargets=[[x, FLOOR_Y - 113, FLOOR_Y] for x in P1_HAND_TARGETS])
    poses = {}
    for pose, c in cells.items():
        pivot_x = round(c['core'][0])
        reach = None
        if pose == 'robot-slam':
            # Facing right, the reaching hand must stay on screen at maxX (and mirrored at minX).
            room = (960 - SLAM_RANGE['maxX'] - SLAM_RANGE['margin']) / full_scale
            right = c['box'][0] + c['box'][2]
            shift = max(0, int(np.ceil(right - pivot_x - room)))
            pivot_x += shift
            # The trailing side cannot also fit: a charge that starts at an edge facing inward leaves
            # this much of the back leg past the screen edge (the pose is drawn at the core's scale).
            back = (pivot_x - c['box'][0]) * full_scale
            reach = dict(SLAM_RANGE, pivotAheadOfCoreSheetPx=shift,
                         reachEdgeAtMaxX=round(SLAM_RANGE['maxX'] + (right - pivot_x) * full_scale, 1),
                         backEdgeStartingAtMaxXFacingLeft=round(SLAM_RANGE['maxX'] + back, 1),
                         backPastScreen=round(max(0, SLAM_RANGE['maxX'] + back - 960), 1))
        box_h = c['sole'] - c['box'][1]
        core_y = FLOOR_Y - (c['sole'] - c['core'][1]) * full_scale
        poses[pose] = dict(crop=c['crop'], pivot=[pivot_x - c['crop'][0], c['sole'] - c['crop'][1]],
                           sourceHeight=box_h, height=round(box_h * full_scale), drawHeight=round(box_h * full_scale, 3),
                           core=c['core'], corePixels=c['corePixels'], parts=c['parts'],
                           screen=dict(top=round(FLOOR_Y - box_h * full_scale, 1),
                                       left=round(480 - (pivot_x - c['box'][0]) * full_scale, 1),
                                       right=round(480 + (c['box'][0] + c['box'][2] - pivot_x) * full_scale, 1),
                                       core=[round(480 + (c['core'][0] - pivot_x) * full_scale, 1), round(core_y, 1)],
                                       coreFromAim=[round((c['core'][0] - pivot_x) * full_scale, 1),
                                                    round(core_y - (FLOOR_Y - CORE_LIFT), 1)]),
                           **({'reach': reach} if reach else {}))
    audit = dict(sheet=Path(sheet).name, sheetSha256=sha(sheet), source=SOURCE, sourceSha256=sha(ASSETS / SOURCE),
                 grid=list(GRID), key=stats, coreLift=CORE_LIFT, floorY=FLOOR_Y, fullScale=full_scale,
                 upper=upper, poses=poses)
    AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    return audit


def compile_one(output, height, crop, pivot):
    subprocess.run([sys.executable, str(ROOT / 'compile_boss_assets.py'), '--source', SOURCE, '--output', output,
                    '--height', str(height), '--crop', *map(str, crop), '--pivot', *map(str, pivot)],
                   cwd=ROOT, check=True)


def compile_poses():
    audit = json.loads(AUDIT.read_text(encoding='utf8'))
    if sha(ASSETS / audit['source']) != audit['sourceSha256']:
        raise ValueError('Atlas differs from audited input: ' + audit['source'])
    u = audit['upper']
    compile_one('shouki-weekly-robot-upper-sprites-v1.json', u['legacyHeight'], u['crop'], u['pivot'])
    for pose, row in audit['poses'].items():
        compile_one(f'shouki-weekly-{pose}-sprites-v1.json', row['height'], row['crop'], row['pivot'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sheet', type=Path, help='original magenta sheet; re-keys and re-measures')
    a = p.parse_args()
    if a.sheet:
        audit = measure(a.sheet)
        print(json.dumps({k: audit[k] for k in ('key', 'fullScale')}, indent=1))
        print(json.dumps(audit['upper'], indent=1))
    compile_poses()


if __name__ == '__main__':
    main()
