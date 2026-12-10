"""Replay ordinary WA04 escape inputs after a warning visible in the rendered frame."""
import argparse
import gzip
import json
from pathlib import Path

import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from audit_wolf_spin_inputs import setup


WARNING_COLOR = '#aff2ff'
ROUTES = ('walk', 'walk-dodge', 'early-dodge', 'jump', 'hold-jump')


def initial_state(core, vm, origin, x):
    side = 1 if x >= origin else -1
    return setup(core, vm, origin, side, x, 'WA04')


def observe_warning(core, vm, origin, x):
    # All five policies stand still before seeing the warning, so one observation
    # can serve the entire group from an identical starting state.
    state, _, _ = initial_state(core, vm, origin, x)
    idle = vm.table()
    for tick in range(1, 109):
        core.step(state, 1/60, idle)
        frame = core.frame(state, 'sprite', 'h48c32')
        rects = [d for d in frame.draws.values()
                 if d.kind == 'rect' and d.color == WARNING_COLOR]
        if rects:
            lo = min(d.x for d in rects) + state.camera
            hi = max(d.x + d.w for d in rects) + state.camera
            return tick, lo, hi, frame.weeklyBoss.x
    raise AssertionError(f'No visible charge warning at {origin=}, {x=}')


def plan_escape(observation, x, reaction, lag, route):
    tick, lo, hi, start = observation
    options = [max(20, lo-16), min(940, hi+16)]
    options = [v for v in options if v+10 <= lo or v-10 >= hi]
    assert options
    destination = min(options, key=lambda v: abs(v-x)) if lo-10 < x < hi+10 else x
    # Estimate the moving front from the two visible ends and the learned duration.
    far = hi-38 if hi-start > start-lo else lo+38
    progress = min(1, max(0, (x-start)/(far-start))) if far != start else 0
    contact = tick + 60 + round(23*progress)
    arrival = tick + reaction + lag
    scheduled = {
        'walk': None,
        'jump': max(arrival, contact-20),
        'walk-dodge': max(arrival+1, contact-5),
        'early-dodge': max(arrival+1, tick+54),
        'hold-jump': max(arrival, tick+42),
    }
    return destination, scheduled[route]


def trial(core, vm, origin, x, reaction, lag, route, observation):
    state, _, actor = initial_state(core, vm, origin, x)
    held = {key: vm.table_from({key: True} if key != 'stay' else {})
            for key in ('stay', 'jump', 'left', 'right')}
    destination, submit = plan_escape(observation, x, reaction, lag, route)
    jumping = route in ('jump', 'hold-jump')
    hits = []
    for tick in range(1, 109):
        key = 'stay'
        if tick > observation[0] + reaction + lag:
            if jumping and submit < tick <= submit + 40:
                key = 'jump'
            if not jumping and abs(destination-actor.x) > 2:
                key = 'left' if destination < actor.x else 'right'
            if submit is not None and tick == submit+1:
                core.action(state, 'jump' if jumping else 'dodge')
        hp = actor.hp
        core.step(state, 1/60, held[key])
        if actor.hp < hp:
            hits.append([tick, hp, actor.hp])
    return [origin, x, reaction, lag, route, list(observation[:3]), submit, hits]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--packed', type=Path)
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    if args.packed:
        ctx, vm = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        core = ctx.C
    else:
        vm, core = engine.L, engine.C
    rows, unsafe = [], []
    positions = range(20, 941, 20) if args.full else (210, 390, 450, 480, 510, 570, 750)
    for origin in ((210, 480, 750) if args.full else (480,)):
        for x in positions:
            observed = observe_warning(core, vm, origin, x)
            delays = [(r, d) for r in (15, 24) for d in (0, 15, 30)] if origin == 480 else [(24, 30)]
            for reaction, lag in delays:
                group = [trial(core, vm, origin, x, reaction, lag, route, observed) for route in ROUTES]
                if all(row[-1] for row in group):
                    unsafe.append([origin, x, reaction, lag])
                rows.extend(group)
    result = {'routes': rows, 'noSafeRoute': unsafe}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(gzip.compress(json.dumps(result, separators=(',', ':')).encode(), mtime=0))
    print(len(rows), 'routes;', len(unsafe), 'unresolved conditions', unsafe[:10])
    if unsafe:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
