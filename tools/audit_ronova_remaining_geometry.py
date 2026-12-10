"""Replay Ronova RN02/RN03/RN06/RN09/RN12 at 60 Hz and compare hit geometry with active drawings."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from runtime import runtime
from audit_boss_geometry import compare, overlay, rectangles

# (move, branch, expected to submit a hit)
CASES = [
    ('RN02', '', True), ('RN02', 'wall', True),
    ('RN03', 'split', False), ('RN03', 'collected', False), ('RN03', 'life1', False),
    ('RN06', 'fail', True), ('RN06', 'exempt', False), ('RN06', 'protected', False),
    ('RN09', '', False), ('RN09', 'afterRN12', False), ('RN09', 'afterRN08', False),
    ('RN12', 'p3timeout', True), ('RN12', 'p4timeout', True),
    ('RN12', 'p3arrived', False), ('RN12', 'p4arrived', False), ('RN12', 'waived', False),
]


def spans(frames):
    periods = []
    for t in frames:
        if periods and periods[-1][1] == t - 1:
            periods[-1][1] = t
        else:
            periods.append([t, t])
    return periods


def measure(start, spec, move, branch, expect_hit, direction, out, max_distance):
    tick, first, last = start(spec, move, branch, direction)
    side = 'L' if direction < 0 else 'R'
    name = f'{move}-{side}' + (f'-{branch}' if branch else '')
    hit_ticks, draw_ticks, warn_ticks, failed, rows, events = [], [], [], [], [], {}
    worst_key, worst = (-1, -1), None
    stop = recover = None
    for frame in range(first, last + 1):
        observed, hits, damage, warning, ev, stop, recover = tick(frame)
        assert observed == frame
        hit, draw = rectangles(hits), rectangles(damage)
        if len(warning):
            warn_ticks.append(frame)
        ev = [ev[i] for i in range(1, len(ev) + 1)]
        if ev:
            events[frame] = ev
        if hit:
            hit_ticks.append(frame)
        if draw:
            draw_ticks.append(frame)
        if not hit and not draw:
            continue
        metrics = compare(hit, draw)
        temporal = bool(hit) != bool(draw)
        distances = [metrics[k] for k in ('invisible_max_distance_px', 'visual_only_max_distance_px')]
        spatial = any(d is None or d > max_distance for d in distances)
        if temporal or spatial:
            failed.append(frame)
        rows.append({'tick': frame, 'hit': bool(hit), 'active_drawing': bool(draw), **metrics})
        key = (int(temporal), metrics['invisible_area_px'] + metrics['visual_only_area_px'])
        if key > worst_key:
            worst_key, worst = key, (frame, hit, draw)
    if bool(hit_ticks) != expect_hit:
        failed.append('expected-hit' if expect_hit else 'unexpected-hit')
    filename = None
    if worst:
        filename = f'{name}-f{worst[0]}.png'
        overlay(out / filename, *worst[1:])
    def worst_px(key):
        values = [r[key] for r in rows if r[key] is not None]
        return max(values) if values else 0
    hit_periods = spans(hit_ticks)
    warnings = spans(warn_ticks)
    for period in hit_periods:
        before = [w[0] for w in warnings if w[0] <= period[0]]
        period.append(None if not before else before[-1])
    return name, {
        'move': move, 'branch': branch or 'default', 'facing': direction,
        'frames': last - first + 1, 'firstTick': first, 'lastTick': last,
        'castStop': stop, 'recoveryStart': recover,
        'failedTicks': failed,
        'hitPeriods': [{'start': a, 'end': b, 'precedingWarningStart': w} for a, b, w in hit_periods],
        'activeDrawingPeriods': spans(draw_ticks),
        'warningPeriods': warnings,
        'timingErrorFrames': sum(r['hit'] != r['active_drawing'] for r in rows),
        'maxInvisiblePx': worst_px('invisible_max_distance_px'),
        'maxVisualOnlyPx': worst_px('visual_only_max_distance_px'),
        'presentationOnly': not expect_hit,
        'events': events,
        'overlay': filename,
        'activeFrames': rows,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT / 'evidence/boss-geometry/ronova-remaining')
    p.add_argument('--max-distance', type=float, default=8.0)
    p.add_argument('--module-ref', help='Read production Lua from this Git revision')
    p.add_argument('--only', nargs='+')
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    lua, core = runtime()

    def module(name):
        if args.module_ref and not name.startswith('tools/'):
            src = subprocess.check_output(['git', 'show', f'{args.module_ref}:{name}.lua'], cwd=ROOT)
            return lua.execute(src.decode('utf8'))
        return lua.execute((ROOT / (name + '.lua')).read_text(encoding='utf8'))

    start = module('tools/audit_ronova_remaining_geometry')(core, module)
    matches = json.loads((ROOT / 'content/stygian-matches.json').read_text(encoding='utf8'))['matches']
    cards = json.loads((ROOT / 'docs/stygian-motion-v1/MANIFEST.json').read_text(encoding='utf8'))
    ronova = matches['ronova']
    ronova['cards'] = {c['id']: c for c in cards['entries'] if c['boss'] == 'ronova'}
    cases = {}
    for move, branch, expect in CASES:
        if args.only and move not in args.only:
            continue
        for direction in (-1, 1):
            spec = lua.table_from(ronova, recursive=True)
            name, row = measure(start, spec, move, branch, expect, direction, args.out, args.max_distance)
            cases[name] = row
            print(name, 'hit', row['hitPeriods'], 'draw', row['activeDrawingPeriods'],
                  'over', row['maxVisualOnlyPx'], 'under', row['maxInvisiblePx'],
                  'timing', row['timingErrorFrames'], 'FAIL' if row['failedTicks'] else 'ok')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    source = args.module_ref or commit
    total = sum(r['frames'] for r in cases.values())
    active = sum(len(r['activeFrames']) for r in cases.values())
    failed_frames = sum(len(r['failedTicks']) for r in cases.values())
    if not args.only:
        (args.out / 'results.json').write_text(json.dumps(
            {'fps': 60, 'view_px': [960, 540], 'max_distance_px': args.max_distance,
             'max_timing_error_frames': 0, 'cases': cases}, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
        (args.out / 'stage.json').write_text(json.dumps(
            {'stage': {'kind': 'source-lua', 'sourceCommit': source},
             'geometry': {'cases': len(cases), 'failedFrames': failed_frames,
                          'totalFrames': total, 'activeFrames': active}},
            ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    bad = [n for n, r in cases.items() if r['failedTicks']]
    print(f'{len(cases) - len(bad)}/{len(cases)} cases passed', bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
