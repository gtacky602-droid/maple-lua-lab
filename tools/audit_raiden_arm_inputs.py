"""React to visible Raiden arm sweeps using ordinary movement, dodge or jump."""

import argparse
import json
from pathlib import Path
import audit_boss_reaction_routes as engine
from audit_surveyor_pendulum_inputs import CONDITIONS
from audit_capitano_close_timing import packed_runtime

KEYS = ("WR10", "WR11", "WR11.sweep", "WR13")


def setup(core, key, x):
    s = core.new(12)
    core.action(s, "story_start")
    core.grantExp(s, engine.LEVELS[47]["maple_reference_total_exp_to_reach"], "quest")
    core.enterStoryNode(s, "inazuma-town")
    core.enterStoryNode(s, "raiden-thunder-echo-arena")
    w, spec = core.currentWeeklyBoss(s)
    a = s.actors[1]
    s.actors[2].hp = 0
    a.x, a.y, a.vy, a.ground, a.inv = x, 480, 0, True, 0
    w.stage, w.armor, w.armorTime, w.flowerCount, w.sinceFlower = (
        "armored",
        spec.armor.max,
        0,
        0,
        0,
    )
    w.armorWindow = engine.L.table()
    w.primary.x = 480
    w.rest = 0
    w.armorIndex = list(spec.armorOrder.values()).index(key) + 1
    engine.step(s)
    assert w.cast.key == key
    return s, w, spec, a


def trial(key, x, r, d, route):
    core = engine.C
    s, w, spec, a = setup(core, key, x)
    c = w.cast
    issued = {}
    known = set()
    dest = None
    hits = []
    inputs = []
    while c.t < c.move.recovery:
        t = c.t
        # Notice changes at first display, target lock and WR13's landing warning.
        if t in (0, 180, *c.move.locks.values()):
            frame = core.frame(s, "rect", "standard")
            warnings = list(frame.weeklyBoss.warnings.values())
            if warnings:
                assert any(
                    g.kind == "rect" and g.h == 3 and g.color in ("#f4e9ff", "#bd9afa")
                    for g in frame.draws.values()
                )
            for b in warnings:
                mark = (b.lo, b.hi, b.starts)
                if mark in known:
                    continue
                known.add(mark)
                if b.lo <= a.x <= b.hi:
                    # A later, narrower sweep can be visible at the same time.
                    # Stop outside all connected warnings instead of overwriting
                    # the first dodge target with an interior point.
                    left, right = b.lo, b.hi
                    for other in sorted(warnings, key=lambda w: w.lo):
                        if other.lo <= right and other.hi >= left:
                            left, right = min(left, other.lo), max(right, other.hi)
                    options = [v for v in (left - 16, right + 16) if 20 <= v <= 940]
                    target = min(options, key=lambda v: abs(a.x - v))
                    issued[t + r + d] = (
                        target,
                        min(
                            v.starts for v in warnings if v.lo <= right and v.hi >= left
                        ),
                    )
        if route != "idle" and t in issued:
            dest, start = issued[t]
            inputs.append([t, dest, start])
        if route == "dodge" and t - 1 in issued and abs(a.x - dest) > 5:
            core.action(s, "dodge")
        before = a.hp
        engine.step(
            s,
            left=dest is not None and a.x > dest + 2,
            right=dest is not None and a.x < dest - 2,
        )
        if a.hp < before:
            hits.append([t + 1, before - a.hp, round(a.x, 1)])
    return [key, x, r, d, route, inputs, hits]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--floor", action="store_true")
    args = p.parse_args()
    if args.packed:
        ctx, vm = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    starts = (
        range(20, 941, 20)
        if args.floor
        else (100, 190, 275, 355, 445, 510, 580, 648, 720, 815, 920)
    )
    conditions = [(24, 30)] if args.floor else CONDITIONS
    rows = [
        trial(k, x, r, d, m)
        for k in KEYS
        for x in starts
        for m, r, d in [("idle", 0, 0)]
        + [(m, r, d) for m in ("walk", "dodge") for r, d in conditions]
    ]
    for k in KEYS:
        group = [v for v in rows if v[0] == k and v[4] != "idle"]
        cases = {tuple(v[1:4]) for v in group}
        safe = {tuple(v[1:4]) for v in group if not v[-1]}
        print(k, len(safe), len(cases), sorted(cases - safe))
    args.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
