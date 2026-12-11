"""Replay Dvalin WD01-WD08 at 60 Hz and compare real hits with attack drawings.

Zones use the common audit's body-overlap convention (a 20x50 body touching the zone is hit).
The inline bolt test is probed with feet positions and eroded by the body box to get its zone.
The floor hazard tests the feet only, so it is compared in feet space above the floor (y<480).
Omen and afterglow drawings (dragon.vfxInks) are not attack drawings; their frames are listed
per case with the cast tick so their lengths can be compared with DVALIN.md.
"""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime import runtime
from audit_boss_geometry import raster

H, W = 540, 960
SIDES = {'L': 132.0, 'R': 828.0, 'L-mid': 435.6}


def cases():
    for move in ('WD01', 'WD02', 'WD03', 'WD04', 'WD06', 'WD07'):
        for side in SIDES:
            yield f'{move}-{side}', dict(order=[move], x=SIDES[side], frames='total')
    # Mirror of L-mid: both bolts of a pair travel right.
    yield 'WD04-R-mid', dict(order=['WD04'], x=960 - SIDES['L-mid'], frames='total')
    for side in SIDES:
        # Five bites follow so the 600-tick hazard ages and expires under casts.
        yield f'WD05-{side}', dict(order=['WD05'] + ['WD02'] * 5, x=SIDES[side], frames=960)
        # Exposure pauses the hazard; it then re-warns for 60 ticks before biting again.
        yield f'WD05-{side}-rewarn', dict(order=['WD05', 'WD08'], second=['WD02'], x=SIDES[side], frames=1400)
    for side in ('L', 'R'):
        yield f'WD08-{side}', dict(order=['WD08'], x=SIDES[side], frames='total')
        # Guard broken while four bolts are in flight: the cast switches to WD08.
        yield f'WD08-{side}-break', dict(order=['WD04'], x=SIDES[side], frames=120 + 534, breakAt=['WD04', 120])


def stadium(x0, x1, y, radius, vertical):
    left, right = min(x0, x1), max(x0, x1)
    scale = radius / vertical
    yy, xx = np.mgrid[0:H, 0:W] + .5
    dx = np.maximum(0, np.maximum(left - xx, xx - right))
    dy = np.abs(yy - y) * scale
    return dx * dx + dy * dy < radius * radius


def feet_mask(points):
    mask = np.zeros((H + 80, W), dtype=bool)
    for x, y in points:
        i, j = int(y), int(x)
        if 0 <= i < H + 80 and 0 <= j < W:
            mask[i, j] = True
    return mask


def body_zone(feet):
    # Feet f are hit when the body [f.x-10,f.x+10]x[f.y-50,f.y] touches the zone,
    # so zone z holds when every z+(dx,dy), dx in -10..10, dy in 0..50, is a hit foot.
    return binary_erosion(feet, structure=np.ones((51, 21), bool), origin=(-25, 0))[:H]


def metrics(hit, draw):
    result = {}
    for name, a, b in (('invisible', hit, draw), ('visual_only', draw, hit)):
        delta = a & ~b
        result[name + '_area_px'] = int(delta.sum())
        if not delta.any():
            result[name + '_max_distance_px'] = 0
        elif not b.any():
            result[name + '_max_distance_px'] = None
        else:
            result[name + '_max_distance_px'] = round(float(distance_transform_edt(~b)[delta].max()), 3)
    return result


def save_overlay(path, hit, draw):
    pixels = np.full((H, W, 3), (24, 33, 49), dtype=np.uint8)
    pixels[hit & draw] = (220, 225, 235)
    pixels[hit & ~draw] = (255, 85, 72)
    pixels[draw & ~hit] = (46, 201, 232)
    Image.fromarray(pixels).save(path)


def run(lua, start, spec, name, case, out, tolerance):
    order = lua.table_from(case['order'])
    second = lua.table_from(case['second']) if 'second' in case else None
    brk = lua.table_from(case['breakAt']) if 'breakAt' in case else None
    tick = start(spec, order, second, case['x'], brk)
    total = spec.moves[case['order'][0]].total if case['frames'] == 'total' else case['frames']
    rows, failed, periods = [], [], {'attack': [], 'hazard': []}
    warning, hazard_cue = [], []
    vfx = {'omen': [], 'fade': []}
    sprite_outside = 0
    worst = ((-1, -1), None)
    for n in range(1, total + 1):
        f = tick(n)
        rect = lambda t: tuple(tuple(r.values()) for r in t.values())
        hit = raster(rect(f.area))
        for c in f.capsule.values():
            hit |= stadium(*c.values())
        probe = [tuple(p.values()) for p in f.probe.values()]
        # Each bolt's zone is derived separately: two bolts side by side must not
        # turn the gap between them into a zone.
        for owner in sorted({q[5] for q in probe if q[2] != 'WD05'}):
            hit |= body_zone(feet_mask([q[:2] for q in probe if q[2] != 'WD05' and q[5] == owner]))
        floor = feet_mask([q[:2] for q in probe if q[2] == 'WD05'])[:480]
        draw = raster(rect(f.fill))
        sprites = [raster(rect(group)) for group in f.orb.values()]
        purple = raster(rect(f.purple))[:480]
        if len(f.purpleCue):
            if hazard_cue and hazard_cue[-1][1] == n - 1:
                hazard_cue[-1][1] = n
            else:
                hazard_cue.append([n, n])
        for kind in vfx:
            if len(f[kind]):
                spans = vfx[kind]
                if spans and spans[-1]['end'] == n - 1 and spans[-1]['move'] == f.move:
                    spans[-1]['end'], spans[-1]['endTick'] = n, f.tick
                else:
                    spans.append({'start': n, 'end': n, 'move': f.move, 'startTick': f.tick, 'endTick': f.tick})
        if len(f.pale):
            if warning and warning[-1][1] == n - 1:
                warning[-1][1] = n
            else:
                warning.append([n, n])
        row = {'frame': n, 'move': f.move, 'tick': f.tick}
        bad = False
        for channel, a, b in (('attack', hit, draw), ('hazard', floor, purple)):
            if not a.any() and not b.any():
                continue
            m = metrics(a, b)
            timing = bool(a.any()) != bool(b.any())
            spatial = any(d is None or d > tolerance for d in
                          (m['invisible_max_distance_px'], m['visual_only_max_distance_px']))
            row[channel] = {'hit': bool(a.any()), 'active_drawing': bool(b.any()), **m}
            if channel == 'attack' and a.any() and sprites:
                # An orb touching the hit zone must be inside it; other orbs are still falling.
                outside = sum(int((sprite & ~a).sum()) for sprite in sprites if (sprite & a).any())
                row[channel]['orb_outside_area_px'] = outside
                sprite_outside = max(sprite_outside, outside)
                if outside:
                    bad = True
            if a.any():
                p = periods[channel]
                if p and p[-1]['end'] == n - 1:
                    p[-1]['end'] = n
                else:
                    p.append({'start': n, 'end': n, 'move': f.move, 'tick': f.tick})
            score = (int(timing), m['invisible_area_px'] + m['visual_only_area_px'])
            if timing or spatial:
                bad = True
            if score > worst[0]:
                worst = (score, (n, channel, a, b))
        if len(row) > 3:
            rows.append(row)
        if bad:
            failed.append(n)
    overlay = None
    if worst[1]:
        n, channel, a, b = worst[1]
        if b.shape[0] < H:
            a = np.vstack([a, np.zeros((H - a.shape[0], W), bool)])
            b = np.vstack([b, np.zeros((H - b.shape[0], W), bool)])
        overlay = f'{name}-{channel}-f{n}.png'
        save_overlay(out / overlay, a, b)

    def worst_of(key):
        values = [r[c][key] for r in rows for c in ('attack', 'hazard') if c in r]
        values = [v for v in values if v is not None]
        return max(values, default=0)
    timing = sum(1 for r in rows for c in ('attack', 'hazard') if c in r and r[c]['hit'] != r[c]['active_drawing'])
    return {
        'frames': total, 'failedTicks': failed, 'hitPeriods': periods, 'paleCueFrames': warning,
        'hazardCueFrames': hazard_cue, 'omenFrames': vfx['omen'], 'fadeFrames': vfx['fade'],
        'maxOrbOutsideAreaPx': sprite_outside,
        'timingErrorFrames': timing,
        'maxInvisiblePx': worst_of('invisible_max_distance_px'),
        'maxVisualOnlyPx': worst_of('visual_only_max_distance_px'),
        'activeFrames': len(rows), 'overlay': overlay, 'rows': rows,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT / 'evidence/boss-geometry/dvalin-remaining')
    p.add_argument('--max-distance', type=float, default=0.0)
    p.add_argument('--only', nargs='+')
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if not args.only:
        for old in args.out.glob('*.png'):
            old.unlink()
    lua, core = runtime()

    def module(name):
        return lua.execute((ROOT / (name + '.lua')).read_text(encoding='utf8'))
    start = module('tools/audit_dvalin_remaining_geometry')(core, module)
    weekly = json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses']
    spec = lua.table_from(next(b for b in weekly if b['controller'] == 'dvalin'), recursive=True)
    results = {}
    for name, case in cases():
        if args.only and name not in args.only and name.split('-')[0] not in args.only:
            continue
        r = run(lua, start, spec, name, case, args.out, args.max_distance)
        results[name] = r
        print(name, 'PASS' if not r['failedTicks'] else f'FAIL {len(r["failedTicks"])} frames',
              'timing', r['timingErrorFrames'], 'invisible', r['maxInvisiblePx'], 'visual_only', r['maxVisualOnlyPx'],
              {k: [(q['start'], q['end']) for q in v] for k, v in r['hitPeriods'].items() if v},
              {k: [(q['start'], q['end']) for q in v] for k, v in (('omen', r['omenFrames']), ('fade', r['fadeFrames'])) if v})
    if args.only:
        return 0 if all(not r['failedTicks'] for r in results.values()) else 1
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(['git', 'status', '--porcelain', '--', 'weekly-dvalin.lua'], cwd=ROOT, text=True).strip())
    (args.out / 'frames.json.gz').write_bytes(gzip.compress(
        json.dumps({k: v['rows'] for k, v in results.items()}, separators=(',', ':')).encode(), mtime=0))
    cases_out = {k: {kk: vv for kk, vv in v.items() if kk != 'rows'} for k, v in results.items()}
    (args.out / 'results.json').write_text(json.dumps({
        'fps': 60, 'view_px': [W, H], 'max_distance_px': args.max_distance, 'max_timing_error_frames': 0,
        'cases': cases_out}, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    failed = sum(len(v['failedTicks']) for v in results.values())
    blob = subprocess.check_output(['git', 'hash-object', 'weekly-dvalin.lua'], cwd=ROOT, text=True).strip()
    stage = {'stage': {'kind': 'source-lua', 'sourceCommit': commit, 'workingTreeDirty': dirty,
                       'module': 'weekly-dvalin.lua', 'moduleBlob': blob},
             'geometry': {'cases': len(results), 'failedFrames': failed,
                          'totalFrames': sum(v['frames'] for v in results.values()),
                          'activeFrames': sum(v['activeFrames'] for v in results.values())}}
    (args.out / 'stage.json').write_text(json.dumps(stage, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(f'{sum(not v["failedTicks"] for v in results.values())}/{len(results)} cases passed')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
