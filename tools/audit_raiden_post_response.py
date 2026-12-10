"""Measure the first incoming WR12 front from the first specific bright post."""

from argparse import ArgumentParser
import json
from pathlib import Path
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from audit_raiden_arm_inputs import setup
from audit_surveyor_pendulum_inputs import CONDITIONS


def first(x, r, d, method):
    s, w, spec, a = setup(engine.C, "WR12", x)
    c = w.cast
    cue = delivery = None
    hits = []
    command = None
    finish = None
    first_front = None
    while c.t < 206:
        t = c.t
        if cue is None:
            # This pulse identifies the firing post. At t60 the inactive
            # silhouettes of all three are already visible, without ordering.
            if c.posts:
                f = engine.C.frame(s, "rect", "standard")
                post = next(
                    (
                        g
                        for g in f.draws.values()
                        if g.kind == "rect"
                        and g.w == 72
                        and g.h == 3
                        and g.color == "#f4e9ff"
                    ),
                    None,
                )
                if post:
                    cue = t
                    origin = post.x + s.camera + 36
                    assert origin == 240
                    delivery = t + r + d
                    # Jump a few ticks before the visible incoming low front:
                    # never act before the reaction and input queue give control.
                    # Estimate travel from launch, current range, speed and half-width.
                    first_front = 120 + max(0, (abs(x - origin) - 24) * 60 / 440)
                    command = max(delivery, int(first_front) - 12)
        if method == "jump" and t == command:
            engine.C.action(s, "jump")
        if t == command:
            finish = t
        before = a.hp
        engine.step(
            s,
            jump=method == "jump"
            and command is not None
            and command <= t < command + 45,
        )
        if a.hp < before:
            hits.append([c.t, before - a.hp, round(a.x, 2), round(a.y, 2)])
    return [x, r, d, method, cue, delivery, finish, first_front, hits]


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    a = p.parse_args()
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    xs = (100, 160, 196, 216, 228, 240, 252, 264, 284, 320, 400, 480, 600, 720, 840)
    rows = [
        first(x, r, d, m)
        for x in xs
        for m, r, d in [("idle", 0, 0)] + [("jump", r, d) for r, d in CONDITIONS]
    ]
    print(
        [
            (x, sum(not row[-1] for row in rows if row[0] == x and row[3] == "jump"))
            for x in xs
        ]
    )
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
