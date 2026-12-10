"""Replay Doctor False Moon WM09-WM18 at 60 Hz and compare submitted hit areas with active drawings."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from runtime import runtime
from audit_boss_geometry import audit, compare, overlay, raster, rectangles  # noqa: F401 (shared raster/compare)

OUT = ROOT / 'evidence/boss-geometry/false-moon-remaining'
# (case, kind). 'hit' cases must submit collision; 'none' cases must submit none
# and must never show an active (attack) drawing.
CASES = []
for side in ('L', 'R'):
    CASES += [
        (f'WM09-{side}-obey', 'none'), (f'WM09-{side}-violate', 'hit'),
        (f'WM10-{side}-obey', 'none'), (f'WM10-{side}-violate-facing', 'hit'), (f'WM10-{side}-violate-turn', 'hit'),
        (f'WM11-{side}', 'none'),
        (f'WM12-{side}', 'hit'), (f'WM12-{side}-wm10', 'hit'),
        (f'WM13-{side}', 'hit'), (f'WM13-{side}-enter', 'hit'),
        (f'WM14-{side}', 'none'),
        (f'WM15-{side}', 'hit'), (f'WM15-{side}-kill', 'hit'), (f'WM15-{side}-exit', 'hit'),
        (f'WM16-{side}', 'none'), (f'WM16-{side}-settle', 'none'),
        (f'WM17-{side}', 'none'),
        (f'WM18-{side}', 'none'),
    ]


def periods(ticks):
    out = []
    for t in ticks:
        if out and out[-1][1] == t - 1:
            out[-1][1] = t
        else:
            out.append([t, t])
    return out


def silent(start, spec, case, direction):
    """Presentation-only replay: no hit and no active drawing on any tick."""
    tick, first, last, info = start(spec, case, direction)
    hits, active, warn = [], [], []
    for frame in range(first, last + 1):
        t, hit, damage, warning = tick(frame)
        assert t == frame
        if len(hit):
            hits.append(frame)
        if len(damage):
            active.append(frame)
        if len(warning):
            warn.append(frame)
    failed = sorted(set(hits) | set(active))
    return {'presentation_only': True, 'frames': last - first + 1, 'firstTick': first, 'lastTick': last,
            'failedTicks': failed, 'hitPeriods': periods(hits), 'activeDrawingPeriods': periods(active),
            'warningPeriods': periods(warn), 'overlay': None, 'maxInvisiblePx': 0, 'maxVisualOnlyPx': 0,
            'timingErrorFrames': len(set(hits) ^ set(active))}, info


def measured(start, spec, case, direction, args):
    holder = {}

    def wrapped(spec_, move, dir_):
        tick, first, last, info = start(spec_, move, dir_)
        holder['info'] = info
        return tick, first, last
    row = audit(wrapped, spec, case, direction, OUT, args)
    frames = row['active_frames']
    worst = lambda key: max((f[key] for f in frames if f[key] is not None), default=0)
    return {'frames': row['frames_checked'], 'failedTicks': row['failed_ticks'],
            'hitPeriods': [[p['start'], p['end']] for p in row['hit_periods']],
            'warningToHitSeconds': [p['warning_to_hit_seconds'] for p in row['hit_periods']],
            'warningPeriods': row['warning_frames_inclusive'],
            'activeDrawingTicks': [f['tick'] for f in frames if f['active_drawing']],
            'overlay': row['overlay'], 'maxInvisiblePx': worst('invisible_max_distance_px'),
            'maxVisualOnlyPx': worst('visual_only_max_distance_px'),
            'maxInvisibleAreaPx': worst('invisible_area_px'), 'maxVisualOnlyAreaPx': worst('visual_only_area_px'),
            'timingErrorFrames': row['timing_error_frames'], 'pass': row['pass']}, holder['info']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--max-distance', type=float, default=8.0)
    p.add_argument('--max-timing-frames', type=int, default=0)
    p.add_argument('--only', nargs='+')
    args = p.parse_args()
    args.packed = None
    OUT.mkdir(parents=True, exist_ok=True)
    lua, core = runtime()

    def module(name):
        return lua.execute((ROOT / (name + '.lua')).read_text(encoding='utf8'))
    start = module('tools/audit_false_moon_remaining_geometry')(core, module)
    weekly = json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses']
    boss = next(b for b in weekly if b['controller'] == 'false_moon')
    for old in OUT.glob('*.png'):
        old.unlink()
    cases, total, active = {}, 0, 0
    for case, kind in CASES:
        if args.only and case.split('-')[0] not in args.only:
            continue
        spec = lua.table_from(boss, recursive=True)
        direction = -1 if '-L' in case else 1
        if kind == 'none':
            row, info = silent(start, spec, case, direction)
        else:
            row, info = measured(start, spec, case, direction, args)
            active += len(row['activeDrawingTicks'])
        state = info()
        row['events'] = [e for e in state.events.values() if e.startswith('false-moon:')]
        row['sceneSwitches'] = state.scenes
        row['finalCast'] = state.finalCast or None
        total += row['frames']
        cases[case] = row
        print(case, 'frames', row['frames'], 'hits', row['hitPeriods'], 'failed', len(row['failedTicks']),
              'over/under', row['maxVisualOnlyPx'], row['maxInvisiblePx'], 'timing', row['timingErrorFrames'])
    # Behavioural guards on the branches (fail loudly if a branch did not happen).
    for case, row in cases.items():
        ev = row['events']
        if '-obey' in case:
            assert not any(':violation:' in e or e.endswith(':WM12') for e in ev), (case, ev)
            assert any(e.endswith(':success') for e in ev), (case, ev)
        if 'violate' in case or case.startswith('WM12'):
            assert any(':violation:' in e for e in ev) and 'false-moon:WM12' in ev, (case, ev)
        if case.endswith('-enter'):
            assert 'false-moon:WM13:confirm' in ev and row['finalCast'] == 'WM14', (case, ev)
        if case.endswith('-exit'):
            assert 'false-moon:WM15:exit' in ev and row['finalCast'] == 'WM16', (case, ev)
        if case.startswith('WM18'):
            assert ev.count('false-moon:WM18:scene') == 2 and row['sceneSwitches'] == 2, (case, ev)
        if case.startswith('WM17'):
            assert 'false-moon:WM17:heal' in ev, (case, ev)
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    failed = sum(len(r['failedTicks']) for r in cases.values())
    (OUT / 'results.json').write_text(json.dumps({'fps': 60, 'view_px': [960, 540], 'max_distance_px': args.max_distance,
        'max_timing_error_frames': args.max_timing_frames, 'cases': cases}, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (OUT / 'stage.json').write_text(json.dumps({'stage': {'kind': 'source-lua', 'sourceCommit': sha,
        'modules': ['weekly-false-moon.lua', 'weekly-false-moon-attacks.lua']},
        'geometry': {'cases': len(cases), 'failedFrames': failed, 'totalFrames': total, 'activeFrames': active}},
        ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(f'{sum(not r["failedTicks"] for r in cases.values())}/{len(cases)} cases passed; failed frames {failed}')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
