"""Replay Heretic WH01/WH10/WH13/WH14/WH19/WH20 at 60 Hz and compare hits with active drawings."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tools'))
from runtime import runtime
from audit_boss_geometry import compare, overlay, rectangles

OUT = ROOT / 'evidence/boss-geometry/heretic-remaining'
# (move, facing, branch). WH13/WH14/WH19-afterchant run the real trial controller.
CASES = [
    ('WH01', None), ('WH10', None),
    ('WH13', 'fail'), ('WH13', 'open'), ('WH13', 'success'),
    ('WH14', 'floor'), ('WH14', 'upper'),
    ('WH19', None), ('WH19', 'afterchant'),
    ('WH20', None),
]
# Moves without a damage window of their own. WH13's branches include its WH15 children.
NO_DAMAGE = {'WH01', 'WH10', 'WH14', 'WH19', 'WH20'}


def spans(flags):
    out = []
    for tick, on in flags:
        if on:
            if out and out[-1][1] == tick - 1:
                out[-1][1] = tick
            else:
                out.append([tick, tick])
    return out


def run_case(make, spec, move, facing, branch, args):
    nxt, outcome = make(spec, move, facing, branch)
    rows, failures, timing = [], [], 0
    worst_key, worst = (-1, -1), None
    hit_flags, warn_flags = [], []
    info_rows = []
    max_over = max_under = 0
    frames = 0
    while True:
        r = nxt()
        if r is None:
            break
        tick, hits, damage, warning, info = r
        frames += 1
        hit, draw = rectangles(hits), rectangles(damage)
        hit_flags.append((tick, bool(hit)))
        warn_flags.append((tick, bool(len(warning))))
        info_rows.append({k: info[k] for k in ('pushes', 'damageCalls', 'impactCalls', 'attackStyledOutsideHazards',
                                               'bossTargetable', 'actorHp') if info[k] is not None})
        info_rows[-1]['tick'] = tick
        if info['wall']:
            info_rows[-1]['wall'] = dict(info['wall'])
        bad = info['damageCalls'] != 0 or info['attackStyledOutsideHazards'] != 0
        if not hit and not draw:
            if bad:
                failures.append(tick)
            continue
        metrics = compare(hit, draw)
        temporal = bool(hit) != bool(draw)
        timing += temporal
        d = [metrics['invisible_max_distance_px'], metrics['visual_only_max_distance_px']]
        if temporal or bad or any(x is None or x > args.max_distance for x in d) or move in NO_DAMAGE:
            failures.append(tick)
        if d[0] is not None:
            max_under = max(max_under, d[0])
        if d[1] is not None:
            max_over = max(max_over, d[1])
        rows.append({'tick': tick, 'hit': bool(hit), 'active_drawing': bool(draw), **metrics})
        key = (int(temporal), metrics['invisible_area_px'] + metrics['visual_only_area_px'])
        if key > worst_key:
            worst_key, worst = key, (tick, hit, draw)
    hit_periods = spans(hit_flags)
    warn_periods = spans(warn_flags)
    for period in hit_periods:
        before = [w for w in warn_periods if w[0] <= period[0]]
        period.append(before[-1][0] if before else None)
    side = 'L' if facing < 0 else 'R'
    name = f'{move}-{side}' + (f'-{branch}' if branch else '')
    picture = None
    if worst:
        picture = f'{name}-f{worst[0]}.png'
        overlay(OUT / picture, *worst[1:])
    pushes = sum(r.get('pushes', 0) for r in info_rows)
    wall_ticks = sum('wall' in r for r in info_rows)
    exposure = spans([(r['tick'], r['bossTargetable']) for r in info_rows])
    result = {
        'move': move, 'facing': facing, 'branch': branch, 'frames': frames,
        'firstTick': hit_flags[0][0] if hit_flags else None, 'lastTick': hit_flags[-1][0] if hit_flags else None,
        'next': outcome(),
        'presentationOnly': move in NO_DAMAGE,
        'failedTicks': sorted(set(failures)),
        # [first, last, preceding warning start]; inclusive ticks.
        'hitPeriods': hit_periods, 'warningPeriods': warn_periods,
        'activeFrames': len(rows), 'timingErrorFrames': timing,
        'maxOverPx': max_over, 'maxUnderPx': max_under, 'overlay': picture,
        'damageCalls': sum(r['damageCalls'] for r in info_rows),
        'impactCalls': sum(r['impactCalls'] for r in info_rows),
        'attackStyledDrawsOutsideHazards': sum(r['attackStyledOutsideHazards'] for r in info_rows),
        'actorHpEnd': info_rows[-1]['actorHp'] if info_rows else None,
        'wallTicks': wall_ticks, 'pushEvents': pushes,
        'bossTargetableFrames': exposure,
        'frameDetails': rows,
    }
    if move == 'WH14':
        walls = [r['wall'] for r in info_rows if 'wall' in r]
        result['wall'] = {'xStart': walls[0]['x'], 'xEnd': walls[-1]['x'], 'gapTop': walls[0]['gapTop'],
                          'gapBottom': walls[0]['gapBottom'], 'upper': walls[0]['upper']} if walls else None
    return name, result


def wh20_static(spec):
    """WH20 is a name-only management item: nothing may start it."""
    sources = {n: (ROOT / n).read_text(encoding='utf8') for n in ('weekly-heretic.lua', 'weekly-heretic-attacks.lua')}
    references = {n: len(re.findall(r'WH20', text)) for n, text in sources.items()}
    moves = spec['moves']
    scheduled = (set(spec['p1Order']) | set(spec['p2Order']) |
                 {k for m in moves.values() for k in m.get('children_before_break', []) + m.get('children_after_break', [])})
    started = set(re.findall(r"'(WH\d\d)'", sources['weekly-heretic.lua']))
    return {'luaReferences': references, 'inRotationOrChildren': 'WH20' in scheduled,
            'literalStartKeysInController': sorted(started), 'total': moves['WH20']['total'],
            'windows': moves['WH20']['windows'], 'shots': moves['WH20']['shots']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--max-distance', type=float, default=8.0)
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob('*.png'):
        old.unlink()
    weekly = json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses']
    spec = next(b for b in weekly if b['controller'] == 'heretic')
    lua, core = runtime()
    module = lambda name: lua.execute((ROOT / (name + '.lua')).read_text(encoding='utf8'))
    make = module('tools/audit_heretic_remaining_geometry')(core, module)
    table = lua.table_from(spec, recursive=True)
    cases = {}
    for move, branch in CASES:
        for facing in (-1, 1):
            table = lua.table_from(spec, recursive=True)
            name, result = run_case(make, table, move, facing, branch, args)
            cases[name] = result
            print(name, result['frames'], 'frames', 'hits', result['hitPeriods'], 'fail', len(result['failedTicks']),
                  'over', result['maxOverPx'], 'under', result['maxUnderPx'], 'next', result['next'])
    static = wh20_static(spec)
    if static['inRotationOrChildren'] or 'WH20' in static['literalStartKeysInController'] or any(static['luaReferences'].values()):
        for side in 'LR':
            cases[f'WH20-{side}']['failedTicks'].append(-1)
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    (OUT / 'results.json').write_text(json.dumps({
        'fps': 60, 'view_px': [960, 540], 'max_distance_px': args.max_distance, 'max_timing_error_frames': 0,
        'wh20Static': static, 'cases': cases}, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    failed = sum(len(c['failedTicks']) for c in cases.values())
    (OUT / 'stage.json').write_text(json.dumps({
        'stage': {'kind': 'source-lua', 'sourceCommit': sha},
        'geometry': {'cases': len(cases), 'failedFrames': failed,
                     'totalFrames': sum(c['frames'] for c in cases.values()),
                     'activeFrames': sum(c['activeFrames'] for c in cases.values())}},
        ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(f'{sum(not c["failedTicks"] for c in cases.values())}/{len(cases)} cases passed, failed frames {failed}')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
