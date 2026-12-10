"""Shared helpers for weekly-boss audits that compare recorded hit areas with the attack-colour drawing.

A controller is loaded from patched source text. The patch only adds calls to the
global MAPLE_AUDIT(key, kind, x, y, w, h) at the point where the production code
tests a hazard, so every recorded rectangle is evaluated on the same tick and with
the same numbers as the real damage test. Drawings are read from the controller's
own observe() output.
"""
import json
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

from audit_raiden_arm_geometry import enclosed_region, raster

ROOT = Path(__file__).resolve().parents[1]


def patch_source(source, edits):
    for old, new in edits:
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    return source


@contextmanager
def patched_files(patches):
    """Serve patched text to runtime() for the named root files only."""
    original = Path.read_text

    def read_text(self, *args, **kwargs):
        text = original(self, *args, **kwargs)
        try:
            name = self.resolve().relative_to(ROOT).as_posix()
        except ValueError:
            return text
        edits = patches.get(name)
        return patch_source(text, edits) if edits else text

    Path.read_text = read_text
    try:
        yield
    finally:
        Path.read_text = original


def masks(hit_rects, ink_rects, floor):
    """Hit mask clipped at the walkable floor and the region enclosed by the attack ink."""
    hit = raster(hit_rects)
    hit[floor:] = False
    drawn = enclosed_region(raster(ink_rects))
    drawn[floor:] = False
    return hit, drawn


def compare(hit, drawn):
    out = {}
    for name, a, b in (('under', hit, drawn), ('over', drawn, hit)):
        delta = a & ~b
        out[name + '_px'] = int(delta.sum())
        if not delta.any():
            out[name + '_max_distance_px'] = 0
        elif not b.any():
            out[name + '_max_distance_px'] = None
        else:
            out[name + '_max_distance_px'] = round(float(distance_transform_edt(~b)[delta].max()), 3)
    return out


def overlay(path, hit, drawn, crop=None):
    pixels = np.full((*hit.shape, 3), (24, 33, 49), dtype=np.uint8)
    pixels[hit & drawn] = (220, 225, 235)
    pixels[hit & ~drawn] = (255, 85, 72)
    pixels[drawn & ~hit] = (46, 201, 232)
    image = Image.fromarray(pixels)
    if crop:
        image = image.crop(crop)
    image.save(path)


def summarise(name, rows, max_distance):
    """rows: per tick dicts with tick, hit(bool), drawn(bool), under/over metrics."""
    hit_ticks = [r['tick'] for r in rows if r['hit']]
    ink_ticks = [r['tick'] for r in rows if r['drawn']]
    timing = sorted(set(hit_ticks) ^ set(ink_ticks))
    spatial = [r['tick'] for r in rows if r['hit'] and r['drawn'] and any(
        r[k] is None or r[k] > max_distance for k in ('under_max_distance_px', 'over_max_distance_px'))]
    exact = [r['tick'] for r in rows if r['hit'] and r['drawn'] and (r['under_px'] or r['over_px'])]

    def runs(ticks):
        out = []
        for t in ticks:
            if out and out[-1][1] == t - 1:
                out[-1][1] = t
            else:
                out.append([t, t])
        return out

    hit_runs, ink_runs = runs(hit_ticks), runs(ink_ticks)
    return {
        'frames': len(rows),
        'hitPeriods': hit_runs,
        'attackColourPeriods': ink_runs,
        'contactMinusColourStart': [h[0] - d[0] for h, d in zip(hit_runs, ink_runs)] if len(hit_runs) == len(ink_runs) else None,
        'contactMinusColourEnd': [h[1] - d[1] for h, d in zip(hit_runs, ink_runs)] if len(hit_runs) == len(ink_runs) else None,
        'timingErrorTicks': timing,
        'spatialErrorTicks': spatial,
        'ticksWithPixelDifference': len(exact),
        'maxUnderPx': max((r['under_px'] for r in rows if r['hit']), default=0),
        'maxOverPx': max((r['over_px'] for r in rows if r['drawn']), default=0),
        'maxUnderDistancePx': max((r['under_max_distance_px'] or 0 for r in rows if r['hit']), default=0),
        'maxOverDistancePx': max((r['over_max_distance_px'] or 0 for r in rows if r['drawn']), default=0),
        'failedTicks': len(set(timing) | set(spatial)),
    }


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def render(path, draws, camera, hit, crop=None):
    """Paint the controller's rectangle draws and outline the recorded hit area in red."""
    from PIL import ImageColor
    canvas = np.zeros((540, 960, 3), dtype=float)
    canvas[:] = (30, 36, 44)
    for d in draws:
        if d.kind != 'rect' or not d.color or not str(d.color).startswith('#'):
            continue
        l, r = max(0, int(np.ceil(d.x + camera - .5))), min(960, int(np.ceil(d.x + camera + d.w - .5)))
        t, b = max(0, int(np.ceil(d.y - .5))), min(540, int(np.ceil(d.y + d.h - .5)))
        if l < r and t < b:
            alpha = 1 if d.opacity is None else float(d.opacity)
            canvas[t:b, l:r] = canvas[t:b, l:r] * (1 - alpha) + np.array(ImageColor.getrgb(d.color)[:3]) * alpha
    edge = hit & ~(np.roll(hit, 1, 0) & np.roll(hit, -1, 0) & np.roll(hit, 1, 1) & np.roll(hit, -1, 1))
    canvas[edge] = (255, 40, 40)
    image = Image.fromarray(canvas.astype(np.uint8))
    if crop:
        image = image.crop(crop)
    image.save(path)
