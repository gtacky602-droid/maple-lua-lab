"""Key a magenta ChatGPT pose sheet and compile each cell at the idle sprite's scale and floor.

With --sheet the original sheet is keyed into assets/<boss>-weekly-poses-source-v1.png and every
crop, floor pivot and height is measured into evidence/<boss>-weekly-pose-audit.json.  Without it
the retained atlas is checked against that audit and the sprites are recompiled, as the Andrius and
Dvalin builders do.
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

# Pixels at least this far toward magenta (min(R,B)-G) are background; the sheets use #FF00FF.
BACKGROUND = 48
# Edge pixels keep at most this much magenta after despill, so no pink rim survives quantization.
SPILL = 12
EDGE = 2
# 'connected' keying: distance from the sheet background colour, and the R/B balance of a blended rim.
CORE = 90
BALANCE = 60

BOSSES = {
    'false-moon': dict(
        idle='false-moon-weekly-idle-sprites-v1.json',
        grid=(4, 2),
        poses=['low', 'point', 'palm', 'guard', 'float', 'lean', 'drop'],
        # The idle draws its body and staff at 148 px; the body alone (hair top to sole) is the
        # scale reference.  The upright point/palm cells carry the same body in the sheet.
        reference=['point', 'palm'],
        airborne=['float', 'lean'],
        accents=[],
        # The idle carries the floating staff beside the body; lift it out so every pose keeps it
        # at the same place relative to the feet.
        staff=True,
    ),
    'heretic': dict(
        idle='heretic-weekly-idle-sprites-v1.json',
        grid=(3, 3),
        poses=['palm', 'direct', 'fist', 'spread', 'throw', 'raise', 'hold', 'collapse', 'rise'],
        # The current idle is the open-palm pose of the same character.
        reference=['palm'],
        airborne=['throw'],
        accents=[],
        key='connected',
        airborneAnchor='bbox',
    ),
    'azhdaha': dict(
        idle='azhdaha-idle-sprites.json',
        grid=(4, 2),
        poses=['shoulder', 'hip', 'coil', 'tail', 'horn', 'brow', 'recoil', 'brace'],
        # The idle is a different, longer-tailed drawing of the same dragon: no sheet pose shares
        # its height, so scale by the span of the planted feet of the two neutral stances instead.
        reference=['horn', 'brace'],
        metric='feet',
        liftedFoot=['coil'],
        # Drawn at legacy*(176*3.34)/220 above floorY 480 in a 540 px view (weekly-azhdaha.lua).
        fit=dict(floorY=480, margin=2, drawPerLegacy=176 * 3.34 / 220),
        airborne=[],
        accents=[],
        speck=16,
    ),
    'childe': dict(
        idle='childe-idle-sprites.json',
        grid=(3, 2),
        # Order-31 sheet: the water bow is part of every cell.  P1 (human form) only; P2 keeps the
        # weaponless idle and P3 the foul legacy body.
        poses=['bow-ready', 'bow-raise', 'bow-draw', 'bow-loose', 'bow-redraw', 'bow-lower'],
        # The idle is the same standing figure without the bow; the bow hangs below the hair line.
        reference=['bow-ready'],
        airborne=[],
        accents=[],
        # The red scarf and its crimson tips must survive the key.
        key='connected',
    ),
    'signora': dict(
        idle='signora-idle-sprites.json',
        grid=(4, 2),
        # Order-32 sheet, cryo form only (the pyro form keeps its idle).  Names carry a prefix so the
        # pose viewer's shared label table does not mix them with other bosses' keys.
        poses=['frost-ready', 'frost-lift', 'frost-turn', 'frost-close', 'frost-pull', 'frost-point',
               'frost-send', 'frost-lower'],
        # The idle is the same standing figure (crown tips to the hem of the dress).
        reference=['frost-ready'],
        airborne=[],
        accents=[],
        # The crimson cape and wine-red lining must survive the key.
        key='connected',
    ),
    'raiden': dict(
        grid=(3, 3),
        # Order-43 sheet (6-head redraw, 2026-12-12), normal form with the polearm drawn in.  The first
        # cell is the new idle and replaces the old idle; every cell faces right.
        poses=['glaive-idle', 'glaive-ready', 'glaive-sweep', 'glaive-turn', 'glaive-spin', 'glaive-final',
               'glaive-lower', 'glaive-break', 'glaive-rise'],
        reference=['glaive-idle'],
        # Head top (hair ornament included) to sole of the idle, the blade above the head left out, is
        # drawn at the Childe/Signora height (112 and 120 px): 116 px.  weekly-raiden.lua draws the
        # normal form at bodyHeight 112 for the 112 px grid, so drawn px = legacy px.
        metric='target',
        target=dict(drawPx=116, drawPerLegacy=112 / 112),
        headTop={'glaive-idle': [101, 0, 250, 418]},
        airborne=[],
        accents=[],
        key='connected',
        # The blade's violet shading lies within 90 of #FF00FF; the sheet background itself stays
        # within 25, so a tighter core keeps the blade whole.
        core=40,
        # The raised blades and the braids cross the even cell lines.
        fitCells=True,
        # weekly-raiden.lua walks the normal form within x 98..862; every blade tip must stay on screen.
        reachFit=dict(minX=98, maxX=862, margin=2, drawPerLegacy=112 / 112),
        # The sword form (WR03/04/06) draws the new idle without the polearm and the code sword in the
        # right hand.  The blade and the shaft above the fist are cleared; the stub under the fist is
        # left as the sword's grip end.
        derived={'normal': dict(base='glaive-idle', erase=[[226, 0, 330, 168]], hand=[240, 177],
                               source='raiden-weekly-sword-source-v1.png')},
    ),
    'narwhal': dict(
        idle='narwhal-phantom-idle-sprites-v1.json',
        grid=(4, 2),
        # Order-35 sheet, the inner phantom only (the whale keeps its art).  Names carry a prefix so the
        # pose viewer's shared label table does not mix them with other bosses' keys.  All cells face
        # right like the idle except phantom-collapse, which weekly-narwhal.lua mirrors.  phantom-throw
        # is drawn without the sword (WV09's sword is in flight); the eighth cell is empty.
        poses=['phantom-ready', 'phantom-vertical', 'phantom-horizontal', 'phantom-spin', 'phantom-throw',
               'phantom-gather', 'phantom-collapse'],
        # The idle is the same standing figure holding the sword up (blade tip to sole).
        reference=['phantom-ready'],
        airborne=[],
        accents=[],
        # The violet armour and hair must survive the key.
        key='connected',
        # The visor glow, hair highlights and gems lie within 90 of the sheet background; the
        # background itself stays within 27, so a tighter core keeps them.
        core=40,
        fitColumns=True,
        # The gather's sword tip hangs below the soles; the kneeling collapse rests on its lowest knee
        # and shin, so its whole width is the support.
        soles={'phantom-throw': [851, 100, 342], 'phantom-gather': [851, 545, 784],
               'phantom-collapse': [862, 946, 1257]},
    ),
    'knave': dict(
        idle='knave-weekly-single-sprites-v1.json',
        grid=(4, 2),
        # Order-34 sheet (redrawn with the blade in front), single-scythe form only (the double form
        # keeps its idle).  Every cell faces right like the idle and every attack holds the blade on
        # the facing side.  scythe-lean is drawn without the scythe (the thrown blade is in flight).
        # The eighth cell (a spinning leap) is left out: the leaping cards WK05 and WK18 belong to the
        # double form.
        poses=['scythe-ready', 'scythe-sweep', 'scythe-turn', 'scythe-hook', 'scythe-reap', 'scythe-throw',
               'scythe-lean'],
        # The idle is the same standing figure holding the scythe upright.  The sheet holds the
        # scythe a little lower against the body, so the scale reference is hair top to sole.
        reference=['scythe-ready'],
        metric='hair',
        hairTop=dict(idle=[470, 240, 900, 700], sheet={'scythe-ready': [200, 88, 340, 220]}),
        # Sole line and shoe span (sheet px, [bottom, left, right)) where the blade rests in the foot
        # band (sweep, reap) or the soles sit above the row's lowest sole (reap).
        soles={'scythe-sweep': [417, 457, 729], 'scythe-reap': [856, 44, 255]},
        airborne=[],
        accents=[],
        # The crimson scythe and coat lining must survive the key.
        key='connected',
        # The sweep, the reap and the throw reach a few px past the even column lines.
        fitColumns=True,
        # weekly-knave.lua keeps the body within x 82..878 and draws it at artHeight 112 for the 112 px
        # idle grid; the blade held out in front must stay on screen from there.
        reachFit=dict(minX=82, maxX=878, margin=2, drawPerLegacy=112 / 112),
    ),
    'knave-double': dict(
        idle='knave-weekly-double-sprites-v1.json',
        grid=(4, 2),
        # Order-38 sheet, double-scythe form (WK11 from t96 and every P2 card).  The wings are part of
        # every cell, as in the idle.  Every cell faces right like the idle and every swing reaches to
        # the facing side.  dual-open has both hands empty (the blades are in flight); dual-kick is a
        # flying kick without the scythes; dual-raise holds both scythes up in the air.
        poses=['dual-ready', 'dual-right', 'dual-left', 'dual-cross', 'dual-finish', 'dual-open', 'dual-kick',
               'dual-raise'],
        # The idle is the same standing figure with both scythes and wings open; scale hair top to sole
        # like the single form (the wing tips are drawn a little differently).
        reference=['dual-ready'],
        metric='hair',
        hairTop=dict(idle=[440, 180, 860, 420], sheet={'dual-ready': [140, 70, 300, 150]}),
        # dual-finish stands on its back shoe only (x 54..107, sole 840; the front foot is behind the
        # blades, whose tips dip 18 px under the sole).  Its pivot is put 84 px ahead of that shoe, the
        # mean back-shoe-to-pivot distance of the two lunging sweeps (dual-right 80, dual-left 88.5).
        # dual-kick is drawn in the air: it keeps the row's sole line (840) and the middle of its box.
        soles={'dual-finish': [840, 54, 275], 'dual-kick': [840, 910, 1238]},
        airborne=['dual-raise'],
        accents=[],
        # The crimson scythes, wings and coat lining must survive the key.
        key='connected',
        fitColumns=True,
        # weekly-knave.lua keeps the body within x 82..878 and draws the double form at its 136 px legacy
        # height; the blades held out in front must stay on screen from there.
        reachFit=dict(minX=82, maxX=878, margin=2, drawPerLegacy=136 / 136),
    ),
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def key_sheet(sheet, mode='global', speck=None, core_distance=CORE):
    rgb = np.asarray(Image.open(sheet).convert('RGB')).astype(int)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    magenta = np.minimum(r, b) - g
    if mode == 'global':
        fg = magenta <= BACKGROUND
        speck = speck or 64
    else:
        # The art itself has crimson and violet (min(R,B)-G above 48).  Only pixels close to the
        # sheet's own background colour are background, plus the blended rim right next to them
        # where R and B stay balanced like the magenta they mix with.
        corners = np.array([rgb[0, 0], rgb[0, -1], rgb[-1, 0], rgb[-1, -1]])
        bg = np.median(corners, axis=0)
        core = np.sqrt(((rgb - bg) ** 2).sum(-1)) < core_distance
        rim = ndimage.binary_dilation(core, structure=np.ones((3, 3)), iterations=EDGE) & ~core
        fg = ~(core | (rim & (magenta > BACKGROUND) & (np.abs(r - b) < BALANCE)))
        speck = speck or 16
    labels, count = ndimage.label(fg, structure=np.ones((3, 3)))
    sizes = ndimage.sum(fg, labels, range(1, count + 1))
    keep = np.isin(labels, [i + 1 for i, s in enumerate(sizes) if s >= speck])
    near = keep & ndimage.binary_dilation(~keep, structure=np.ones((3, 3)), iterations=EDGE)
    out = rgb.copy()
    # Magenta spill keeps R and B balanced; crimson or violet art (only in 'connected' sheets) does not.
    balanced = np.abs(r - b) < BALANCE if mode != 'global' else np.ones_like(near)
    near = near & balanced
    excess = np.clip(magenta - SPILL, 0, None) * near
    out[..., 0] -= excess
    out[..., 2] -= excess
    out = np.clip(out, 0, 255)
    alpha = np.where(keep, 255, 0)
    rgba = np.dstack([out, alpha]).astype(np.uint8)
    after = np.minimum(out[..., 0], out[..., 2]) - out[..., 1]
    stats = dict(
        background=int((~keep).sum()),
        despilledEdgePixels=int((excess > 0).sum()),
        edgePixelsAboveSpill=int(((after > SPILL) & near).sum()),
        opaquePixelsAboveBackground=int(((after > BACKGROUND) & keep & balanced).sum()),
        droppedSpecks=int(sum(1 for s in sizes if s < speck)),
        mode=mode,
        **({"coreDistance": core_distance} if core_distance != CORE else {}),
    )
    return Image.fromarray(rgba, 'RGBA'), keep, stats


def feet_span(solid):
    """Width of the opaque pixels in the lowest 3.5 percent of a figure (front claw to rear foot)."""
    ys, _ = np.nonzero(solid)
    band = max(2, round((ys.max() + 1 - ys.min()) * .035))
    xs = np.nonzero(solid[ys.max() + 1 - band:ys.max() + 1].any(0))[0]
    return int(xs.max() + 1 - xs.min())


def hair_top(rgba, box):
    """First row in box with at least 3 opaque light grey pixels (the top of the white hair)."""
    x0, y0, x1, y1 = box
    r, g, b, a = (rgba[y0:y1, x0:x1, i] for i in range(4))
    hair = (a >= 128) & (r > 150) & (g > 150) & (b > 150) & (abs(r - g) < 20) & (abs(g - b) < 20)
    return int(y0 + np.flatnonzero(hair.sum(1) >= 3)[0])


def body_height(idle):
    """Measure the idle body (largest component) in its source and in display pixels."""
    art = json.loads((ASSETS / idle).read_bytes())
    src = np.asarray(Image.open(ASSETS / art['source']).convert('RGBA'))[..., 3] >= 128
    labels, _ = ndimage.label(src, structure=np.ones((3, 3)))
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    body = labels == sizes.argmax()
    rows = np.flatnonzero(body.any(1))
    box = art['box']
    display = art['profiles']['legacy']['height'] / box[3]
    return dict(source=art['source'], box=box, bodyTop=int(rows[0]), bodyBottom=int(rows[-1] + 1),
                bodySourcePx=int(rows[-1] + 1 - rows[0]), displayPerSourcePx=display,
                bodyDisplayPx=(rows[-1] + 1 - rows[0]) * display, legacyHeight=art['profiles']['legacy']['height'],
                anchorX=art.get('anchorX', .5))


def measure(boss, sheet):
    cfg = BOSSES[boss]
    keyed, mask, stats = key_sheet(sheet, cfg.get('key', 'global'), cfg.get('speck'), cfg.get('core', CORE))
    name = f'{boss}-weekly-poses-source-v1.png'
    cols, rows = cfg['grid']
    height, width = mask.shape
    labels, _ = ndimage.label(mask, structure=np.ones((3, 3)))
    objects = ndimage.find_objects(labels)
    cells = {}
    for i, pose in enumerate(cfg['poses']):
        cx, cy = i % cols, i // cols
        x0, x1 = round(cx * width / cols), round((cx + 1) * width / cols)
        y0, y1 = round(cy * height / rows), round((cy + 1) * height / rows)
        if cfg.get('fitCells'):
            # Redrawn 3x3 sheets: a raised blade or a long braid crosses the even row and column lines.
            # Give the pose every component whose middle lies in its cell and fit the crop to them.
            mine = [i + 1 for i, (sy, sx) in enumerate(objects)
                    if y0 <= (sy.start + sy.stop) / 2 < y1 and x0 <= (sx.start + sx.stop) / 2 < x1]
            if not mine:
                raise ValueError(f'empty cell for {pose}')
            lo = min(objects[i - 1][1].start for i in mine)
            hi = max(objects[i - 1][1].stop for i in mine)
            top = min(objects[i - 1][0].start for i in mine)
            low = max(objects[i - 1][0].stop for i in mine)
            for pad in (EDGE, 0):
                x0, x1 = max(0, lo - pad), min(width, hi + pad)
                y0, y1 = max(0, top - pad), min(height, low + pad)
                if not set(np.unique(labels[y0:y1, x0:x1])) - {0} - set(mine):
                    break
            else:
                raise ValueError(f'{pose} crop overlaps another pose')
        elif cfg.get('fitColumns'):
            # Figures drawn slightly past the even column lines: give the pose every component whose
            # middle lies in its cell, and narrow or widen the crop to them (the row band is kept).
            mine = [i + 1 for i, (sy, sx) in enumerate(objects)
                    if y0 <= (sy.start + sy.stop) / 2 < y1 and x0 <= (sx.start + sx.stop) / 2 < x1]
            if not mine:
                raise ValueError(f'empty cell for {pose}')
            lo = min(objects[i - 1][1].start for i in mine)
            hi = max(objects[i - 1][1].stop for i in mine)
            # Keep an EDGE px margin unless a neighbour's bounding box starts right there.
            for pad in (EDGE, 0):
                x0, x1 = max(0, lo - pad), min(width, hi + pad)
                if not set(np.unique(labels[y0:y1, x0:x1])) - {0} - set(mine):
                    break
            else:
                raise ValueError(f'{pose} crop overlaps another pose')
        cell = mask[y0:y1, x0:x1]
        ys, xs = np.nonzero(cell)
        if len(ys) == 0:
            raise ValueError(f'empty cell for {pose}')
        # Every opaque component inside the cell belongs to this pose.
        touched = set(np.unique(labels[y0:y1, x0:x1])) - {0}
        for lab in touched:
            yy, xx = np.nonzero(labels == lab)
            if xx.min() < x0 or xx.max() >= x1 or yy.min() < y0 or yy.max() >= y1:
                raise ValueError(f'{pose} crosses its cell border')
        cells[pose] = dict(cell=[x0, y0, x1 - x0, y1 - y0], top=int(y0 + ys.min()), bottom=int(y0 + ys.max() + 1),
                           left=int(x0 + xs.min()), right=int(x0 + xs.max() + 1), row=cy)
    soles = cfg.get('soles', {})
    # A blade tip or planted hand a few px below the soles would hang under the floor pivot; the floor
    # covers it, so clear those rows of the pose (counted in the audit).
    pixels = np.asarray(keyed).copy()
    trimmed = {}
    for pose, (sole, _, _) in soles.items():
        c = cells[pose]
        x0, y0, w, h = c['cell']
        below = mask[sole:y0 + h, x0:x0 + w]
        trimmed[pose] = int(below.sum())
        pixels[sole:y0 + h, x0:x0 + w, 3] = 0
        below[:] = False
        c['bottom'] = min(c['bottom'], sole)
    keyed = Image.fromarray(pixels, 'RGBA')
    keyed.save(ASSETS / name, optimize=True)
    # One floor per sheet row: the lowest sole of the grounded poses in that row.
    floors = {}
    for pose, c in cells.items():
        if pose not in cfg['airborne']:
            floors[c['row']] = max(floors.get(c['row'], 0), soles[pose][0] if pose in soles else c['bottom'])
    for r in range(rows):
        if r not in floors and any(c['row'] == r for c in cells.values()):
            # A row of airborne poses only: carry the first row's floor down by the cell pitch.
            floors[r] = floors[0] + round(r * height / rows)
    idle = body_height(cfg['idle']) if cfg.get('idle') else None
    if cfg.get('metric') == 'target':
        # Redrawn sheets replace the idle: the first cell is the new idle.  Scale it so its height
        # (head top to sole, weapon left out) is drawn at target drawPx, the Childe/Signora height.
        target = cfg['target']
        tops = {}
        for p in cfg['reference']:
            box = cfg.get('headTop', {}).get(p)
            if box:
                bx0, by0, bx1, by1 = box
                rows_ = np.flatnonzero(mask[by0:by1, bx0:bx1].any(1))
                tops[p] = int(by0 + rows_[0])
            else:
                tops[p] = cells[p]['top']
        reference = [floors[cells[p]['row']] - tops[p] for p in cfg['reference']]
        sheet_body = sum(reference) / len(reference)
        scale = target['drawPx'] / target['drawPerLegacy'] / sheet_body
        idle = dict(target=target, headTop=tops, headSheetPx=reference)
    elif cfg.get('metric') == 'hair':
        # The scythe held above the head is drawn at a slightly different height in the sheet, so
        # scale by hair top to sole: the first row with at least 3 light, neutral hair pixels.
        hair = cfg['hairTop']
        rgba = np.asarray(Image.open(ASSETS / idle['source']).convert('RGBA')).astype(int)
        idle['hairTop'] = hair_top(rgba, hair['idle'])
        idle['hairDisplayPx'] = (idle['bodyBottom'] - idle['hairTop']) * idle['displayPerSourcePx']
        sheet_rgba = np.asarray(Image.open(ASSETS / name).convert('RGBA')).astype(int)
        tops = {p: hair_top(sheet_rgba, hair['sheet'][p]) for p in cfg['reference']}
        reference = [floors[cells[p]['row']] - tops[p] for p in cfg['reference']]
        sheet_body = sum(reference) / len(reference)
        scale = idle['hairDisplayPx'] / sheet_body
        idle['sheetHairTop'] = tops
    elif cfg.get('metric') == 'feet':
        idle['feetSourcePx'] = feet_span(np.asarray(Image.open(ASSETS / idle['source']).convert('RGBA'))[..., 3] >= 128)
        idle['feetDisplayPx'] = idle['feetSourcePx'] * idle['displayPerSourcePx']
        reference = []
        for p in cfg['reference']:
            x0, y0, w, h = cells[p]['cell']
            reference.append(feet_span(mask[y0:y0 + h, x0:x0 + w]))
        sheet_body = sum(reference) / len(reference)
        scale = idle['feetDisplayPx'] / sheet_body
    else:
        reference = [floors[cells[p]['row']] - cells[p]['top'] for p in cfg['reference']]
        sheet_body = sum(reference) / len(reference)
        scale = idle['bodyDisplayPx'] / sheet_body
    for pose, c in cells.items():
        x0, w = c['cell'][0], c['cell'][2]
        if pose in soles:
            # A blade tip or hand below or beside the soles: the measured shoe span is the support.
            c['foot'] = (soles[pose][1] + soles[pose][2]) / 2 - x0
            continue
        # Horizontal anchor: midpoint of the lowest 3.5 percent of the figure (the support feet).
        band = max(2, round((c['bottom'] - c['top']) * .035))
        ys, xs = np.nonzero(mask[c['bottom'] - band:c['bottom'], x0:x0 + w])
        foot = (xs.min() + xs.max() + 1) / 2
        if pose in cfg['airborne'] and cfg.get('airborneAnchor') == 'bbox':
            # A lone trailing foot is not a support point; keep the figure's middle over the anchor.
            foot = (c['left'] + c['right']) / 2 - x0
        c['foot'] = foot
    fit = cfg.get('fit')
    if fit:
        # The arena draws legacy*drawPerLegacy px above floorY.  Shrink every pose by one factor so the
        # tallest one (leaf tips included) stays margin px inside the top of the 540 px view.
        tallest = max(floors[c['row']] - c['top'] for c in cells.values())
        room = (fit['floorY'] - fit['margin']) / fit['drawPerLegacy']
        fit = dict(fit, matchedScale=scale, factor=min(1, room / (tallest * scale)))
        scale *= fit['factor']
    reach = cfg.get('reachFit')
    if reach:
        # Walking range [minX, maxX] and drawn at legacy*drawPerLegacy.  Shrink every pose by one factor
        # so the farthest blade tip, on either side and in either facing, stays margin px on screen.
        far = max(max(c['right'] - c['cell'][0] - c['foot'], c['cell'][0] + c['foot'] - c['left'])
                  for c in cells.values())
        room = min(reach['minX'], 960 - reach['maxX']) - reach['margin']
        reach = dict(reach, farthestSheetPx=float(far), matchedScale=scale,
                     factor=min(1, room / (far * scale * reach['drawPerLegacy'])))
        scale *= reach['factor']
    poses = {}
    for pose, c in cells.items():
        floor = soles[pose][0] if pose in soles else floors[c['row']]
        x0, y0, w, h = c['cell']
        foot = c['foot']
        box_h = floor - c['top']
        target = box_h * scale
        legacy = round(target)
        poses[pose] = dict(crop=[x0, y0, w, h], pivot=[int(round(foot)), int(floor - y0)], height=legacy,
                           sheetBox=[c['left'], c['top'], c['right'] - c['left'], box_h],
                           liftSheetPx=int(floor - c['bottom']), liftDisplayPx=round(float(floor - c['bottom']) * scale, 3),
                           scaleError=round(legacy / target - 1, 5))
    lifted = cfg.get('liftedFoot', [])
    if lifted:
        # A raised forefoot leaves only the rear feet in the floor band.  Put the figure's middle
        # where the other poses have it: their median distance from figure middle to foot middle.
        offsets = sorted((c['left'] + c['right']) / 2 - c['cell'][0] - c['foot']
                         for p, c in cells.items() if p not in lifted)
        shift = offsets[len(offsets) // 2]
        for pose in lifted:
            c = cells[pose]
            poses[pose]['pivot'][0] = int(round((c['left'] + c['right']) / 2 - c['cell'][0] - shift))
    audit = dict(sheet=Path(sheet).name, sheetSha256=sha(sheet), source=name, sourceSha256=sha(ASSETS / name),
                 key=dict(backgroundMagenta=BACKGROUND, spillLimit=SPILL, edgeWidth=EDGE, **stats),
                 **({'soles': {p: dict(sole=v[0], shoes=v[1:], trimmedPixels=trimmed[p]) for p, v in soles.items()}}
                    if soles else {}),
                 idle=idle, floors={str(k): v for k, v in sorted(floors.items())},
                 referencePoses=cfg['reference'], referenceMetric=cfg.get('metric', 'height'), sheetBodyPx=sheet_body,
                 fit=fit, **({'reachFit': reach} if reach else {}), displayPerSheetPx=scale,
                 poses=poses)
    if cfg.get('derived'):
        audit['derived'] = {name: derived_source(boss, name, spec, keyed, poses, scale)
                            for name, spec in cfg['derived'].items()}
    if cfg.get('staff'):
        audit['staff'] = staff_source(boss)
    out = ROOT / f'evidence/{boss}-weekly-pose-audit.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(audit, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    return audit


def derived_source(boss, name, spec, keyed, poses, scale):
    """Copy one pose's crop with the listed sheet rectangles cleared (a held weapon taken away)."""
    base = poses[spec['base']]
    x0, y0, w, h = base['crop']
    rgba = np.asarray(keyed).copy()
    cell = rgba[y0:y0 + h, x0:x0 + w].copy()
    erased = 0
    for ex0, ey0, ex1, ey1 in spec['erase']:
        part = cell[max(0, ey0 - y0):max(0, ey1 - y0), max(0, ex0 - x0):max(0, ex1 - x0)]
        erased += int((part[..., 3] > 0).sum())
        part[...] = 0
    # Drop specks the erasing cut loose from the weapon.
    solid = cell[..., 3] >= 128
    labels, count = ndimage.label(solid, structure=np.ones((3, 3)))
    sizes = ndimage.sum(solid, labels, range(1, count + 1))
    biggest = int(np.argmax(sizes)) + 1
    loose = (labels > 0) & (labels != biggest)
    erased += int(loose.sum())
    cell[loose] = 0
    out = spec.get('source', f'{boss}-weekly-{name}-source-v1.png')
    Image.fromarray(cell, 'RGBA').save(ASSETS / out, optimize=True)
    rows = np.flatnonzero((cell[..., 3] >= 128).any(1))
    pivot = list(base['pivot'])
    box_h = pivot[1] - int(rows[0])
    legacy = round(box_h * scale)
    row = dict(source=out, sourceSha256=sha(ASSETS / out), base=spec['base'], erase=spec['erase'],
               erasedPixels=erased, crop=[0, 0, w, h], pivot=pivot, height=legacy,
               scaleError=round(legacy / (box_h * scale) - 1, 5))
    if spec.get('hand'):
        # Where the code draws the held weapon, as fractions of the drawn height from the pivot.
        hx, hy = spec['hand']
        row['hand'] = spec['hand']
        row['gripX'] = round((hx - x0 - pivot[0]) / box_h, 4)
        row['gripY'] = round((y0 + pivot[1] - hy) / box_h, 4)
    return row


def staff_source(boss):
    """Copy the idle's non-body components (the detached staff) onto an otherwise empty canvas."""
    cfg = BOSSES[boss]
    art = json.loads((ASSETS / cfg['idle']).read_bytes())
    rgba = np.asarray(Image.open(ASSETS / art['source']).convert('RGBA')).copy()
    solid = rgba[..., 3] >= 128
    labels, _ = ndimage.label(solid, structure=np.ones((3, 3)))
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    body = ndimage.binary_dilation(labels == sizes.argmax(), iterations=1)
    rgba[body] = 0
    name = f'{boss}-weekly-staff-source-v1.png'
    Image.fromarray(rgba, 'RGBA').save(ASSETS / name, optimize=True)
    x, y, w, h = art['box']
    pivot = [round(art['anchorX'] * w), h]
    return dict(source=name, sourceSha256=sha(ASSETS / name), crop=[x, y, w, h], pivot=pivot,
                height=art['profiles']['legacy']['height'])


def compile_poses(boss):
    cfg = BOSSES[boss]
    audit = json.loads((ROOT / f'evidence/{boss}-weekly-pose-audit.json').read_text(encoding='utf8'))
    if sha(ASSETS / audit['source']) != audit['sourceSha256']:
        raise ValueError('Atlas differs from audited input: ' + audit['source'])
    for pose, row in audit['poses'].items():
        accents = [a for c in cfg['accents'] for a in ('--accent-color', c)]
        subprocess.run([sys.executable, str(ROOT / 'compile_boss_assets.py'), '--source', audit['source'],
                        '--output', f'{boss}-weekly-{pose}-sprites-v1.json', '--height', str(row['height']),
                        '--crop', *map(str, row['crop']), '--pivot', *map(str, row['pivot']), *accents],
                       cwd=ROOT, check=True)
    for name, row in audit.get('derived', {}).items():
        if sha(ASSETS / row['source']) != row['sourceSha256']:
            raise ValueError('Derived pose differs from audited input: ' + row['source'])
        subprocess.run([sys.executable, str(ROOT / 'compile_boss_assets.py'), '--source', row['source'],
                        '--output', f'{boss}-weekly-{name}-sprites-v1.json', '--height', str(row['height']),
                        '--crop', *map(str, row['crop']), '--pivot', *map(str, row['pivot'])],
                       cwd=ROOT, check=True)
    if 'staff' in audit:
        row = audit['staff']
        if sha(ASSETS / row['source']) != row['sourceSha256']:
            raise ValueError('Staff differs from audited input: ' + row['source'])
        subprocess.run([sys.executable, str(ROOT / 'compile_boss_assets.py'), '--source', row['source'],
                        '--output', f'{boss}-weekly-staff-sprites-v1.json', '--height', str(row['height']),
                        '--crop', *map(str, row['crop']), '--pivot', *map(str, row['pivot'])],
                       cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('boss', choices=sorted(BOSSES))
    p.add_argument('--sheet', type=Path, help='original magenta sheet; re-keys and re-measures')
    a = p.parse_args()
    if a.sheet:
        audit = measure(a.boss, a.sheet)
        print(json.dumps({k: audit[k] for k in ('key', 'floors', 'sheetBodyPx', 'displayPerSheetPx')}, indent=1))
    compile_poses(a.boss)


if __name__ == '__main__':
    main()
