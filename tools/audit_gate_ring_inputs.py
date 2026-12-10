"""Replay a full gate ring attack using only timed jumps after confirmed warnings."""

from argparse import ArgumentParser
from pathlib import Path
import json
import audit_boss_reaction_routes as engine
from audit_gate_king_steps import setup
from audit_capitano_close_timing import packed_runtime


def trial(key, x, upper, reaction, delay, idle):
    s, w, spec, a = setup(x, key, upper)
    c = w.cast
    windows = [list(pair.values()) for pair in c.move.windows.values()]
    lock = c.move.locks[1]
    cues = [max(lock, start - 74) for start, end in windows]
    commands = []
    hold = -1
    hits = []
    fronts = []
    for t in range(windows[-1][1]):
        if t in cues:
            i = cues.index(t)
            f = engine.C.frame(s, "rect", "standard")
            zones = [
                z for z in f.weeklyBoss.gate.warnings.values() if z.at == windows[i][0]
            ]
            assert zones, (key, t)
            # The hazard may include independent upper and lower lanes. A jump
            # is only needed for a zone at the actor's feet; stay on safe ground.
            exposed = any(
                z.lo <= a.x <= z.hi and z.y - z.h <= a.y <= z.y + 5 for z in zones
            )
            fronts.append([t, round(a.x, 3), round(a.y, 3), exposed])
            if exposed and not idle:
                commands.append(max(t + reaction + delay, windows[i][0] - 21))
        tick = t + 1
        if tick in commands:
            engine.C.action(s, "jump")
            hold = tick + 24
        before = a.hp
        engine.step(s, jump=tick <= hold)
        if a.hp < before:
            hits.append([tick, before - a.hp, round(a.x, 2), round(a.y, 2)])
    return dict(
        x=x,
        upper=upper,
        reaction=reaction,
        delay=delay,
        idle=idle,
        warnings=fronts,
        jumps=commands,
        hits=hits,
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("key", choices=["WT08", "WT13", "WT15"])
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    args = p.parse_args()
    if args.packed:
        ctx, vm = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    cells = [
        trial(args.key, x, upper, r, d, idle)
        for x, upper in [
            (x, False)
            for x in (40, 100, 198, 264, 360, 480, 600, 616, 695, 760, 860, 920)
        ]
        + [(x, True) for x in (240, 700)]
        for r, d, idle in [(0, 0, True)]
        + [(r, d, False) for r in (15, 24) for d in (0, 15, 30)]
    ]
    edge = [
        trial(args.key, x, False, 24, 30, idle)
        for x in range(40, 921, 10)
        for idle in (False, True)
    ]
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(
        json.dumps(dict(cells=cells, floor=edge), separators=(",", ":")) + "\n"
    )
    print(
        args.key,
        [
            (
                sum(not v["hits"] for v in group if not v["idle"]),
                sum(not v["idle"] for v in group),
            )
            for group in [cells, edge]
        ],
    )
