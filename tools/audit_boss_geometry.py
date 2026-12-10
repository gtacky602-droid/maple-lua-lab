"""Replay authored casts, rasterize the runtime hit geometry and exported draw calls at 60 Hz."""
import argparse
from functools import lru_cache
import json
from math import ceil
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime import native, runtime
from audit_packed_roar import load_engine

SIGNORA = ('WS01','WS02','WS02.seeking','WS03','WS04','WS05','WS06','WS07','WS10','WS10.long','WS11','WS12','WS13','WS13.giant','WS14')
CAPTAIN = tuple(f'CP{i:02}' for i in range(1, 10))
RONOVA = ('RN04', 'RN05', 'RN07', 'RN11')
FARKA = ('FK01','FK02','FK03','FK04','FK05','FK06','FK07-A','FK07-B')
MOON = tuple(f'WM{i:02}' for i in range(1,9))
HERETIC = ('WH02','WH03','WH04','WH05','WH06','WH07','WH08','WH09','WH11','WH12','WH15','WH16','WH17','WH18')
SURVEYOR = tuple(f'TS{i:02}' for i in range(1, 10))
XBALANQUE = ('XB01','XB02','XB03','XB04','XB05','XB06','XB07-A','XB07-B','XB07-C','XB08')


def read(name):
    return json.loads((ROOT / 'content' / name).read_text(encoding='utf8'))


def packed_ronova_spec(directory, base):
    # R449 stores the original card (lock 84) in its boot data. Later adapters
    # copy it on start and set lock 42. Supply the same source table as the game.
    if base is None:
        base = directory if (directory / 'MapleBoot.lua').is_file() else directory.parent / 'before'
    if not (base / 'MapleBoot.lua').is_file():
        raise ValueError('Packed Ronova audit requires --packed-base <full matching readback directory>')
    _, ctx = load_engine(base, directory)
    spec = ctx.refs[601].ronova
    assert spec.cards.RN05.id == 'RN05', 'Missing embedded Ronova card data in packed boot refs'
    return native(spec)


def rectangles(lua_rows):
    return tuple(tuple(row[i] for i in range(1, len(row) + 1)) for _, row in lua_rows.items())


def raster(rows):
    mask = np.zeros((540, 960), dtype=bool)
    # Place conditional safe areas last so overlaps between hazards cannot
    # restore pixels which the actual protection rule excludes.
    ordered = sorted(rows, key=lambda row: row[-1]=='safe')
    for x, y, width, height, *angle in ordered:
        safe = angle == ['safe']
        if angle and not safe:
            co, si = np.cos(angle[0]), np.sin(angle[0])
            cx = [x, x+width*co, x-height*si, x+width*co-height*si]
            cy = [y, y+width*si, y+height*co, y+width*si+height*co]
            l, r = max(0, ceil(min(cx)-.5)), min(960, ceil(max(cx)-.5))
            t, b = max(0, ceil(min(cy)-.5)), min(540, ceil(max(cy)-.5))
            if l < r and t < b:
                yy, xx = np.ogrid[t:b,l:r]
                dx, dy = xx+.5-x, yy+.5-y
                u, v = dx*co+dy*si, -dx*si+dy*co
                mask[t:b,l:r] |= (u>=0) & (u<width) & (v>=0) & (v<height)
            continue
        left, right = max(0, ceil(x - .5)), min(960, ceil(x + width - .5))
        top, bottom = max(0, ceil(y - .5)), min(540, ceil(y + height - .5))
        if top < bottom and left < right:
            mask[top:bottom, left:right] = not safe
    return mask


@lru_cache(maxsize=256)
def compare(hit_rects, draw_rects, bottom=540):
    hit, draw = raster(hit_rects)[:bottom], raster(draw_rects)[:bottom]
    # Distances cannot decrease outside the combined footprint. Restrict EDT
    # to this rectangle to keep projectile sweeps inexpensive.
    union = hit | draw
    xs = np.flatnonzero(union.any(axis=0))
    ys = np.flatnonzero(union.any(axis=1))
    if len(xs):
        crop = np.s_[ys[0]:ys[-1]+1, xs[0]:xs[-1]+1]
        hit, draw = hit[crop], draw[crop]
    result = {}
    for name, a, b in [('invisible', hit, draw), ('visual_only', draw, hit)]:
        delta = a & ~b
        result[name + '_area_px'] = int(delta.sum())
        result[name + '_max_distance_px'] = (
            round(float(distance_transform_edt(~b)[delta].max()), 3) if b.any() and delta.any()
            else None if delta.any() else 0
        )
    return result


def overlay(path, hit_rects, draw_rects, bottom=540):
    hit, draw = raster(hit_rects), raster(draw_rects)
    hit[bottom:] = False
    draw[bottom:] = False
    pixels = np.full((*hit.shape, 3), (24, 33, 49), dtype=np.uint8)
    pixels[hit & draw] = (220, 225, 235)
    pixels[hit & ~draw] = (255, 85, 72)
    pixels[draw & ~hit] = (46, 201, 232)
    Image.fromarray(pixels).save(path)


def audit(start, spec, move, direction, output, args):
    tick, first, last, *details = start(spec, move, direction)
    periods, warnings, failures = [], [], []
    interval = None
    latest_warn = None
    worst_key = (-1, -1)
    worst = None
    frames = []
    for frame in range(first, last + 1):
        observed_tick, hits, damage, warning = tick(frame)
        assert observed_tick == frame
        hit, draw = rectangles(hits), rectangles(damage)
        tells = bool(len(warning))
        if tells:
            if not warnings or warnings[-1][1] != frame - 1:
                warnings.append([frame, frame])
                latest_warn = frame
            warnings[-1][1] = frame
        if hit:
            if interval is None:
                interval = {'start': frame, 'end': frame, 'preceding_warning_start': latest_warn}
                periods.append(interval)
            interval['end'] = frame
        else:
            interval = None
        # WM08 uses the feet of a 38x78 body, with an explicit below-floor
        # tolerance. Retain whole-viewport measurements alongside reachable ones.
        metrics = compare(hit, draw, 480 if move=='WM08' else 540)
        temporal = bool(hit) != bool(draw)
        distances = [metrics[k] for k in ('invisible_max_distance_px', 'visual_only_max_distance_px')]
        spatial = any(d is None or d > args.max_distance for d in distances)
        if temporal or spatial:
            failures.append(frame)
        if hit or draw:
            row = {'tick': frame, 'hit': bool(hit), 'active_drawing': bool(draw), **metrics}
            if move=='WM08':
                row['whole_view_including_below_floor'] = compare(hit, draw)
            frames.append(row)
            key = (int(temporal), sum(metrics[k] for k in ('invisible_area_px', 'visual_only_area_px')))
            if move=='WM08':
                whole = row['whole_view_including_below_floor']
                key += (whole['invisible_area_px'] + whole['visual_only_area_px'],)
            if key > worst_key:
                worst_key, worst = key, (frame, hit, draw)
    if move in ('FK06','WM01'):
        # The authored stance transition has no attack windows. Fail if a future
        # change introduces damage until that move gets an attack adapter.
        return {'move': move, 'facing': direction, 'presentation_only': True,
                'frames_checked': last-first+1, 'hit_periods': periods,
                'warning_frames_inclusive': warnings, 'active_frames': frames,
                'pass': not frames, 'overlay': None}
    if not periods:
        raise ValueError(f'{move} submitted no collision; incomplete adapter')
    for interval in periods:
        t = interval['preceding_warning_start']
        interval['warning_to_hit_seconds'] = None if t is None else round((interval['start'] - t) / 60, 4)
    filename = f'{move}-{"left" if direction < 0 else "right"}-f{worst[0]}.png'
    overlay(output / filename, *worst[1:], bottom=480 if move=='WM08' else 540)
    if move=='WM08':
        overlay(output / filename.replace('.png','-whole-view.png'), *worst[1:])
    time_errors = sum(f['hit'] != f['active_drawing'] for f in frames)
    spatial_errors = len(set(failures) - {f['tick'] for f in frames if f['hit'] != f['active_drawing']})
    return {'move': move, 'facing': direction, 'frames_checked': last - first + 1,
            'warning_frames_inclusive': warnings, 'hit_periods': periods, 'active_frames': frames,
            'timing_error_frames': time_errors, 'spatial_error_frames_with_both_masks': spatial_errors,
            'pass': time_errors <= args.max_timing_frames and spatial_errors == 0,
            'failed_ticks': failures, 'overlay': filename,
            **({'cast_lock_tick':details[0]} if args.packed and move=='RN05' else {})}


def inventory(weekly, matches):
    # Recursively collect move identifiers from rotation lists as well as keyed move tables.
    import re
    def keys(node):
        if isinstance(node, dict):
            for k, value in node.items():
                yield from keys(k)
                yield from keys(value)
        elif isinstance(node, list):
            for item in node:
                yield from keys(item)
        elif isinstance(node, str) and re.fullmatch('[A-Z]{2}[0-9]{2}', node):
            yield node
    timing = json.loads((ROOT / 'docs/stygian-motion-v1/MANIFEST.json').read_text(encoding='utf8'))
    coverage = {}
    for boss in weekly:
        coverage['weekly/' + boss['controller']] = {
            k: (k in ('WA10', 'WD03') or boss['controller'] in ('loom','surveyor','azhdaha') or
                boss['controller']=='false_moon' and k in MOON or
                boss['controller']=='signora' and k in SIGNORA or boss['controller']=='heretic' and k in HERETIC) for k in sorted(boss['moves'])}
    for encounter in read('stygian-encounters.json')['encounters']:
        boss = encounter['id']
        ids = set(keys(matches[boss])) | set(matches[boss].get('moves', {}))
        if boss in ('farka', 'rerir', 'ronova'):
            ids.update(entry['id'] for entry in timing['entries'] if entry['boss'] == boss)
        coverage['stygian/' + boss] = {k: (boss == 'capitano' and k in CAPTAIN or
                                            boss == 'ronova' and k in RONOVA or
                                            boss == 'xbalanque' and k.startswith('XB') or
                                            boss == 'farka' and k.startswith('FK')) for k in sorted(ids)}
    return coverage


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT / 'evidence/boss-geometry')
    p.add_argument('--max-distance', type=float, default=8.0)
    p.add_argument('--max-timing-frames', type=int, default=0)
    p.add_argument('--module-ref', help='Read the measured boss/geometry Lua modules from this Git revision')
    p.add_argument('--only', nargs='+', help='Measure only the named moves')
    p.add_argument('--packed', type=Path, help='Read measured module closures from unpacked MapleLogic*.lua')
    p.add_argument('--packed-base', type=Path, help='Full readback for a partial --packed overlay')
    args = p.parse_args()
    if args.max_distance < 0 or args.max_timing_frames < 0:
        p.error('thresholds must be nonnegative')
    args.out.mkdir(parents=True, exist_ok=True)
    lua, core = runtime()
    packed = None
    if args.packed:
        packed = lua.table()
        ctx = lua.table(modules=packed)
        for name in ('MapleLogic009', 'MapleLogic012', 'MapleLogic013'):
            file=args.packed / (name + '.lua')
            if not file.is_file() and args.packed_base:
                file=args.packed_base / file.name
            lua.execute(file.read_text(encoding='utf8'))(ctx)
    def module(name):
        if packed is not None and not name.startswith('tools/'):
            return packed[name]()
        if args.module_ref and not name.startswith('tools/'):
            import subprocess
            src = subprocess.check_output(['git', 'show', f'{args.module_ref}:{name}.lua'], cwd=ROOT)
            return lua.execute(src.decode('utf8'))
        return lua.execute((ROOT / (name + '.lua')).read_text(encoding='utf8'))
    start = module('tools/audit_boss_geometry')(core, module, args.packed is not None)
    weekly = read('weekly-boss-spawns.json')['weeklyBosses']
    matches = read('stygian-matches.json')['matches']
    wolf = next(b for b in weekly if b['controller'] == 'andrius')
    dragon = next(b for b in weekly if b['controller'] == 'dvalin')
    cards = json.loads((ROOT / 'docs/stygian-motion-v1/MANIFEST.json').read_text(encoding='utf8'))
    ronova = matches['ronova']
    ronova['cards'] = {c['id']: c for c in cards['entries'] if c['boss'] == 'ronova'}
    if args.packed and (not args.only or set(args.only).intersection(RONOVA)):
        ronova = packed_ronova_spec(args.packed, args.packed_base)
    suites = [(wolf, ('WA10',)), (dragon, ('WD03',)), (matches['capitano'], CAPTAIN), (ronova, RONOVA)]
    embedded_suites = [('heretic', HERETIC), ('surveyor', SURVEYOR)]
    needed = [(controller, moves) for controller, moves in embedded_suites
              if not args.only or set(args.only).intersection(moves)]
    if args.packed and needed:
        base=args.packed_base or (args.packed if (args.packed/'MapleBoot.lua').exists() else args.packed.parent/'before')
        _, packed_ctx=load_engine(base,args.packed)
        for controller, moves in needed:
            boss = next(b for b in packed_ctx.refs[547].values() if b.controller == controller)
            suites.append((native(boss), moves))
    if args.packed and (not args.only or set(args.only).intersection(XBALANQUE)):
        base = args.packed_base or args.packed
        vm, loaded = load_engine(base, args.packed)
        spec = loaded.refs[601].xbalanque
        state = loaded.C.new(12)
        # D.spawn applies the stage's own card upgrade before any move is started.
        geometry = loaded.modules['stygian-geometry']()
        moves = loaded.modules['stygian-xbalanque-moves']()(loaded.C, geometry)
        controller = loaded.modules['stygian-xbalanque']()(loaded.C, geometry, moves)
        run = vm.table(rules=vm.table(level=188, hp=12000))
        controller.spawn(state, run, spec)
        suites.append((native(run.spec), XBALANQUE))
    azhdaha=None
    if not args.packed:
        for boss in weekly:
            if boss['controller']=='azhdaha':
                if not args.only or any(m.startswith('WZ') for m in args.only):
                    from audit_azhdaha_geometry import azhdaha_start
                    azhdaha=azhdaha_start(lua,core,args.module_ref)
                    suites.append((boss,list(boss['moves'])))
                continue
            if boss['controller'] in ('loom','surveyor'):
                moves = list(boss['moves'])
                if boss['controller'] == 'loom':
                    moves.extend(f'{move}-break{shuttle}' for move in ('LW01','LW04') for shuttle in (1,2))
                suites.append((boss, moves))
            elif boss['controller']=='signora':
                suites.append((boss,SIGNORA))
            elif boss['controller']=='heretic':
                suites.append((boss,HERETIC))
            elif boss['controller']=='false_moon':
                s = core.new(12)
                core.action(s,'story_start')
                core.enterStoryNode(s,'nod-town')
                core.enterStoryNode(s,boss['node'])
                assert any(p.x==0 and p.w>=960 and p.y==480 for p in s.platforms.values())
                suites.append((boss, MOON))
        suites.append((matches['xbalanque'], XBALANQUE))
        farka = matches['farka']
        farka['cards'] = {c['id']: dict(c, variants={v['name']: v for v in c.get('variants', [])})
                          for c in cards['entries'] if c['boss'] == 'farka'}
        suites.append((farka, FARKA))
    audits = [audit(azhdaha if move.startswith('WZ') else start, lua.table_from(spec, recursive=True), move, direction, args.out, args)
              for spec, moves in suites
              for move in moves if not args.only or move in args.only for direction in (-1, 1)]
    measured = {a['move'] for a in audits}
    if args.only and set(args.only) != measured:
        p.error(f'unknown or unsupported move: {set(args.only) - measured}')
    if all('XB07-' + variant in measured for variant in 'ABC'):
        measured.add('XB07')
    if all('FK07-' + variant in measured for variant in 'AB'):
        measured.add('FK07')
    coverage = inventory(weekly, matches)
    for statuses in coverage.values():
        for key in statuses:
            statuses[key] = statuses[key] and key in measured
    report = {'fps': 60, 'view_px': [960, 540], 'max_distance_px': args.max_distance,
              'max_timing_error_frames': args.max_timing_frames, 'coverage': coverage,
              'casts': audits}
    if args.packed and measured.intersection(RONOVA):
        report['packed_RN05_source_lock_ticks'] = ronova['cards']['RN05']['lock_ticks']
    (args.out / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                                           encoding='utf8')
    print(f'{sum(a["pass"] for a in audits)}/{len(audits)} direction/cast pairs passed')
    return 0 if all(a['pass'] for a in audits) else 1


if __name__ == '__main__':
    sys.exit(main())
