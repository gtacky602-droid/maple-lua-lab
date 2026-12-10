"""Replay all four waves after each post visibly brightens, without an entry shield."""

from argparse import ArgumentParser
import json
import math
from pathlib import Path
import audit_boss_reaction_routes as engine
from audit_raiden_arm_inputs import setup
from audit_surveyor_pendulum_inputs import CONDITIONS
from audit_capitano_close_timing import packed_runtime


def trial(x, r, d, route, lead):
    s, w, spec, a = setup(engine.C, "WR12", x)
    c = w.cast
    a.inv = 0
    arrivals = []
    seen = {}
    commands = []
    hits = []
    first = None
    hold = -1
    high = False
    # Standing works from the middle. From some starts a player can take the
    # upper ledge; its x range is read from this actual battlefield.
    plates = [p for p in s.platforms.values() if p.y < 480]
    goal = min(
        (max(p.x + 12, min(x, p.x + p.w - 12)) for p in plates),
        key=lambda g: abs(x - g),
    )
    pulse_ticks = {win - lead for win in c.move.launches.values()}
    while c.t < c.move.recovery:
        t = c.t
        if t in pulse_ticks:
            f = engine.C.frame(s, "rect", "standard")
            bright = sorted(
                int(round(g.x + s.camera + 36))
                for g in f.draws.values()
                if g.kind == "rect" and g.h == 3 and g.w == 72 and g.color == "#f4e9ff"
            )
            assert bright and bright == (
                [240, 480, 720]
                if t == 390 - lead
                else [[240], [480], [720]][
                    list(c.move.launches.values()).index(t + lead)
                ]
            ), (t, bright)
            if first is None:
                first = t
            seen[t] = bright
            for post in bright:
                arrivals.append((t + r + d, t + lead, post))
        move = route == "ledge" and first is not None and t >= first + r + d
        live = [(launch, origin) for allow, launch, origin in arrivals if t >= allow]
        if route != "idle" and a.y > 426 and a.ground:
            near = False
            for launch, origin in live:
                # Walk/ground speed is ~210px/s. Recompute time to contact
                # from the current position with the observed moving front.
                reach = launch + max(0, (abs(a.x - origin) - 24) * 60 / 440)
                tail = launch + (abs(a.x - origin) + 24) * 60 / 440
                if reach - 12 <= t <= tail and t > hold:
                    near = True
            at_ledge = move and abs(a.x - goal) <= 9 and a.y >= 480
            if near or (at_ledge and t > hold):
                engine.C.action(s, "jump")
                hold = t + 50
                commands.append(t)
        before = a.hp
        engine.step(
            s,
            left=move and a.x > goal + 2,
            right=move and a.x < goal - 2,
            jump=t <= hold,
        )
        if a.ground and a.y < 425:
            high = True
        if a.hp < before:
            hits.append([c.t, before - a.hp, round(a.x, 2), round(a.y, 2)])
    return dict(
        x=x, r=r, d=d, route=route, seen=seen, jumps=commands, hits=hits, usedUpper=high
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--lead", type=int, default=60)
    p.add_argument("--floor", action="store_true")
    args = p.parse_args()
    if args.packed:
        ctx, vm = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    xs = (
        list(range(20, 941, 20))
        if args.floor
        else (20, 100, 160, 216, 240, 264, 320, 400, 480, 600, 696, 720, 744, 840, 940)
    )
    trials = [
        trial(x, r, d, m, args.lead)
        for x in xs
        for m, r, d in [("idle", 0, 0)]
        + [
            (m, r, d)
            for m in ("stay", "ledge")
            for r, d in ([(24, 30)] if args.floor else CONDITIONS)
        ]
    ]
    cases = {(v["x"], v["r"], v["d"]) for v in trials if v["route"] != "idle"}
    safe = {
        (v["x"], v["r"], v["d"])
        for v in trials
        if v["route"] != "idle" and not v["hits"]
    }
    print(len(safe), len(cases), sorted(cases - safe))
    args.out.write_text(
        json.dumps(trials, separators=(",", ":")) + "\n", encoding="utf8"
    )
