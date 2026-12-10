"""Isolate every floor and upper lane after a locked tell, including idle victims."""

from argparse import ArgumentParser
from pathlib import Path
import json
import audit_boss_reaction_routes as engine
from audit_gate_king_steps import setup
from audit_capitano_close_timing import packed_runtime


def check(key, x, window, lane, reaction, delay, idle):
    s, w, spec, a = setup(x, key)
    c = w.cast
    start, end = list(c.move.windows[window].values())
    cue = max(c.move.locks[1], start - 74)
    while c.t < cue:
        engine.step(s)
    warnings = [
        z
        for z in engine.C.frame(s, "rect", "standard").weeklyBoss.gate.warnings.values()
        if z.at == start
    ]
    if lane >= len(warnings):
        return
    z = warnings[lane]
    # The encounter's normal targeting has already fixed all lanes. This
    # fixture starts at one individual lane's center, including the high shelf.
    a.x, a.y, a.vy, a.inv, a.ground = (z.lo + z.hi) / 2, z.y, 0, 0, True
    tick = max(cue + reaction + delay, start - 21)
    hits = []
    while c.t + 1 < end:
        t = c.t + 1
        if t == tick and not idle:
            engine.C.action(s, "jump")
        hp = a.hp
        engine.step(s, jump=not idle and tick <= t < tick + 24)
        if a.hp < hp:
            hits.append([t, hp - a.hp])
    return dict(
        aim=x,
        window=window,
        lane=lane,
        cue=cue,
        start=start,
        at=[(z.lo + z.hi) / 2, z.y],
        reaction=reaction,
        delay=delay,
        action=None if idle else tick,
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
    rows = []
    for x in (200, 760):
        for i, count in [(1, 1), (2, {"WT08": 3, "WT13": 2, "WT15": 1}[args.key])]:
            for j in range(count):
                for r, d, idle in [(0, 0, True)] + [
                    (r, d, False) for r in (15, 24) for d in (0, 15, 30)
                ]:
                    row = check(args.key, x, i, j, r, d, idle)
                    assert row is not None
                    rows.append(row)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n")
    print(
        args.key,
        len(rows),
        [
            (r["window"], r["lane"], r["at"], r["hits"])
            for r in rows
            if (r["action"] is None) != bool(r["hits"])
        ],
    )
