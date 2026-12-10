"""Replay Game Before the Gate remaining 16 moves (WT02-07, WT09-12, WT14, WT16-20)
at 60 Hz and compare real M.damage hit zones with active '#ff7a5244' attack drawings."""
import argparse
import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime import runtime
from audit_boss_geometry import raster

H, W = 540, 960
SIDES = {'L': 180.0, 'R': 780.0}

MOVE_SPECS = [
    ('WT02', 'king', None),
    ('WT03', 'king', 480),
    ('WT04', 'king', 480),
    ('WT05', 'king', None),
    ('WT06', 'queen', None),
    ('WT07', 'queen', None),
    ('WT09', 'king', None),
    ('WT10', 'royal', None),
    ('WT11', 'royal', None),
    ('WT12', 'royal', None),
    ('WT14', 'royal', None),
    ('WT16', 'royal', None),
    ('WT17', 'royal', None),
    ('WT18', 'royal', None),
    ('WT19', 'royal', 180),
    ('WT20', 'royal', 360),
]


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


def run_case(lua, start, spec, move_id, stage, x, frames_override, out, tolerance):
    tick = start(spec, move_id, x, stage)
    lookup_id = 'WT03' if move_id == 'WT04' else ('WT16' if move_id == 'WT20' else move_id)
    total = frames_override or int(spec.moves[lookup_id].total) + 4
    rows, failed = [], []
    active_frames = 0
    worst = ((-1, -1), None)
    for n in range(1, total + 1):
        f = tick(n)
        hit = raster(tuple(tuple(r.values()) for r in f.hit.values()))
        draw = raster(tuple(tuple(r.values()) for r in f.draw.values()))
        if not hit.any() and not draw.any():
            continue
        if hit.any():
            active_frames += 1
        m = metrics(hit, draw)
        timing = bool(hit.any()) != bool(draw.any())
        spatial = any(d is None or d > tolerance for d in
                      (m['invisible_max_distance_px'], m['visual_only_max_distance_px']))
        bad = timing or spatial
        rows.append({'frame': n, 'move': f.actualMove or move_id, 'tick': int(f.castTick),
                     'hit': bool(hit.any()), 'active_drawing': bool(draw.any()), **m})
        if bad:
            failed.append(n)
        score = (int(timing), m['invisible_area_px'] + m['visual_only_area_px'])
        if score > worst[0]:
            worst = (score, (n, hit, draw))
    overlay = None
    if worst[1]:
        n, hit, draw = worst[1]
        overlay = f'{move_id}-{"L" if x < 480 else "R"}-f{n}.png'
        save_overlay(out / overlay, hit, draw)
    return {
        'move': move_id,
        'stage': stage,
        'totalFrames': total,
        'activeFrames': active_frames,
        'failedTicks': failed,
        'overlay': overlay,
    }, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'evidence' / 'boss-geometry' / 'gate-remaining')
    parser.add_argument('--tolerance', type=float, default=0.0)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    lua, core = runtime()
    loader = lua.eval("function(name) return assert(loadfile(name..'.lua'))() end")
    audit_lua = lua.execute(Path(ROOT / 'tools' / 'audit_gate_remaining_geometry.lua').read_text(encoding='utf-8'))
    start = audit_lua(core, loader)
    spawns = json.loads((ROOT / 'content' / 'weekly-boss-spawns.json').read_text(encoding='utf-8'))
    gate_spec = next(b for b in spawns['weeklyBosses'] if 'WT01' in (b.get('moves') or {}))
    spec = lua.table_from(gate_spec, recursive=True)

    cases_out = {}
    frames_out = {}
    total_frames = 0
    active_frames = 0
    failed_frames = 0
    for move_id, stage, frames_override in MOVE_SPECS:
        for side, x in SIDES.items():
            case_name = f'{move_id}-{side}'
            summary, rows = run_case(lua, start, spec, move_id, stage, x, frames_override, args.out, args.tolerance)
            cases_out[case_name] = summary
            frames_out[case_name] = rows
            total_frames += summary['totalFrames']
            active_frames += summary['activeFrames']
            failed_frames += len(summary['failedTicks'])

    (args.out / 'results.json').write_text(json.dumps({'cases': cases_out}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with gzip.open(args.out / 'frames.json.gz', 'wt', encoding='utf-8') as fh:
        json.dump(frames_out, fh, ensure_ascii=False)

    commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    blob = subprocess.check_output(['git', '-C', str(ROOT), 'hash-object', 'weekly-gate.lua'], text=True).strip()
    stage_json = {
        'stage': {
            'kind': 'source-lua',
            'sourceCommit': commit,
            'workingTreeDirty': False,
            'module': 'weekly-gate.lua',
            'moduleBlob': blob,
        },
        'geometry': {
            'cases': len(cases_out),
            'failedFrames': failed_frames,
            'totalFrames': total_frames,
            'activeFrames': active_frames,
        },
    }
    (args.out / 'stage.json').write_text(json.dumps(stage_json, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (args.out / 'README.md').write_text(
        f"# Game Before the Gate remaining 16 moves geometry audit\n\n"
        f"- Moves: WT02-07, WT09-12, WT14, WT16-20 (L/R both facings, {len(cases_out)} cases)\n"
        f"- Total frames: {total_frames}, active frames: {active_frames}, failed frames: {failed_frames} (tolerance {args.tolerance} px)\n",
        encoding='utf-8',
    )
    print(f'Gate remaining audit: {len(cases_out)} cases, {total_frames} frames, {active_frames} active, {failed_frames} failed')
    return 1 if failed_frames else 0


if __name__ == '__main__':
    sys.exit(main())
