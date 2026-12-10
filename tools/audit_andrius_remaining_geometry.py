"""Audit weekly Andrius WA02/WA06/WA08/WA09/WA11 hit geometry against the active drawing at 60 Hz.

Hit shapes come from the production calls (hitFieldArea, hitFieldCapsule), the
segment each bolt sweeps on that tick, and the cold-floor hazards evaluated on
that tick. Active drawings are the attack-coloured draws of wolf.observe().
"""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT))
from audit_boss_geometry import audit  # noqa: E402  (also provides compare/overlay/raster)
from runtime import runtime  # noqa: E402

CASES = [
    ('WA02', ''), ('WA02', 'ranged'), ('WA02', 'p2'), ('WA02', 'p2ranged'),
    ('WA06', ''),
    ('WA08', ''),
    ('WA09', ''), ('WA09', 'wall'), ('WA09', 'platform'),
    ('WA11', ''),
]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT / 'evidence/boss-geometry/andrius-remaining')
    p.add_argument('--module-ref', help='Read weekly-andrius.lua from this Git revision')
    p.add_argument('--max-distance', type=float, default=0.0)
    p.add_argument('--max-timing-frames', type=int, default=0)
    p.add_argument('--only', nargs='+', help='Measure only these move IDs')
    args = p.parse_args()
    args.packed = None
    args.out.mkdir(parents=True, exist_ok=True)
    lua, core = runtime()

    def module(name):
        if args.module_ref and not name.startswith('tools/'):
            src = subprocess.check_output(['git', 'show', f'{args.module_ref}:{name}.lua'], cwd=ROOT)
            return lua.execute(src.decode('utf8'))
        return lua.execute((ROOT / (name + '.lua')).read_text(encoding='utf8'))

    start = module('tools/audit_andrius_remaining_geometry')(core, module)
    weekly = json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses']
    wolf = next(b for b in weekly if b['controller'] == 'andrius')
    cases, frames = {}, {}
    total = active = failed = 0
    for move, branch in CASES:
        if args.only and move not in args.only:
            continue
        for direction in (-1, 1):
            key = move + ('-' + branch if branch else '')
            spec = lua.table_from(json.loads(json.dumps(wolf)), recursive=True)
            result = audit(start, spec, key, direction, args.out, args)
            name = f'{move}-{"L" if direction < 0 else "R"}' + ('-' + branch if branch else '')
            rows = result['active_frames']
            over = [r['visual_only_max_distance_px'] for r in rows]
            under = [r['invisible_max_distance_px'] for r in rows]
            worst = lambda values: None if any(v is None for v in values) else max(values, default=0)
            cases[name] = {
                'move': move, 'branch': branch or 'default', 'facing': direction,
                'frames': result['frames_checked'],
                'activeFrames': len(rows),
                'failedTicks': result['failed_ticks'],
                'hitPeriods': result['hit_periods'],
                'warningPeriods': result['warning_frames_inclusive'],
                'hitTicks': sum(r['hit'] for r in rows),
                'activeDrawingTicks': sum(r['active_drawing'] for r in rows),
                'timingErrorFrames': result['timing_error_frames'],
                'maxOverPx': worst(over), 'maxUnderPx': worst(under),
                'maxOverAreaPx': max((r['visual_only_area_px'] for r in rows), default=0),
                'maxUnderAreaPx': max((r['invisible_area_px'] for r in rows), default=0),
                'overlay': result['overlay'], 'pass': result['pass'],
            }
            frames[name] = rows
            total += result['frames_checked']
            active += len(rows)
            failed += len(result['failed_ticks'])
            c = cases[name]
            print(f"{name:22} pass={c['pass']} hit={c['hitTicks']} draw={c['activeDrawingTicks']} "
                  f"timing={c['timingErrorFrames']} over={c['maxOverPx']} under={c['maxUnderPx']} "
                  f"failed={len(c['failedTicks'])}")
    ref = args.module_ref or 'WORKTREE'
    sha = subprocess.check_output(['git', 'rev-parse', args.module_ref or 'HEAD'], cwd=ROOT, text=True).strip()
    dirty = not args.module_ref and bool(subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'weekly-andrius.lua'],
                                                        cwd=ROOT).returncode)
    (args.out / 'results.json').write_text(json.dumps({
        'fps': 60, 'view_px': [960, 540], 'max_distance_px': args.max_distance,
        'max_timing_error_frames': args.max_timing_frames, 'cases': cases}, ensure_ascii=False, indent=1) + '\n',
        encoding='utf8')
    (args.out / 'frames.json.gz').write_bytes(gzip.compress(json.dumps(frames, separators=(',', ':')).encode(), mtime=0))
    (args.out / 'stage.json').write_text(json.dumps({
        'stage': {'kind': 'source-lua', 'sourceCommit': sha, 'module': 'weekly-andrius.lua', 'ref': ref,
                  'uncommittedLua': dirty},
        'geometry': {'cases': len(cases), 'failedFrames': failed, 'totalFrames': total, 'activeFrames': active}},
        indent=1) + '\n', encoding='utf8')
    print(f'{sum(c["pass"] for c in cases.values())}/{len(cases)} cases passed, failed frames {failed}')
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
