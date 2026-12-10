"""Measure normal responses to the three locked landing targets of WT01."""

from pathlib import Path
import argparse
import json
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime


def setup(x, key="WT01", upper=False):
    C = engine.C
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, engine.LEVELS[111]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "mond-town")
    C.enterStoryNode(s, "mond-gate-chess-court")
    w, spec = C.currentWeeklyBoss(s)
    a = s.actors[1]
    s.actors[2].hp = 0
    a.x, a.y, a.vy, a.ground, a.inv = x, spec.floorY, 0, True, 0
    w.pawnsDone, w.rest, w.cast, w.stage = True, 0, None, "king"
    if key in ("WT08", "WT13", "WT15"):
        w.stage = "queen" if key == "WT08" else "royal"
        w.king.hp, w.queen.hp = spec.kingHp, spec.queenHp
        order = spec.queenOrder if w.stage == "queen" else spec.royalOrder
    else:
        order = spec.kingOrder
    if upper:
        a.y = spec.board.top
    w.index = list(order.values()).index(key) + 1
    engine.step(s)
    assert w.cast.key == key
    return s, w, spec, a


def jump_trial(x, index, cue, response, delay, idle=False):
    s, w, spec, a = setup(x)
    attack = [72, 132, 204][index]
    end = [78, 138, 216][index]
    # Prior landings run with normal player physics. Isolate the chosen strike
    # by recording HP immediately before its window and before any next strike.
    action = max(cue + response + delay, attack - 22)
    hits = []
    for tick in range(1, end + 1):
        if not idle and tick == action:
            engine.C.action(s, "jump")
        before = a.hp
        engine.step(s, jump=not idle and action <= tick <= action + 24)
        if tick >= attack and a.hp < before:
            hits.append([tick, before - a.hp])
    return dict(
        x=x,
        step=index + 1,
        cue=cue,
        action=None if idle else action,
        reaction=response,
        delay=delay,
        hits=hits,
        y=a.y,
    )


def cast_trial(x, response, delay, idle, old):
    s, w, spec, a = setup(x)
    cast = w.cast
    cues = {}
    commands = {}
    hits = []
    held = -1
    impacts = (72, 132, 204)
    locks = list(cast.move.locks.values())
    for t in range(216):
        if t in locks:
            frame = engine.C.frame(s, "rect", "standard")
            idx = locks.index(t)
            dots = [
                d
                for d in frame.draws.values()
                if d.kind == "rect" and d.color == "#fff3aa" and d.w == 6 and d.h == 5
            ]
            if not old:
                assert len(dots) == idx + 1, (t, len(dots))
            else:
                assert any(
                    z.at == impacts[idx]
                    for z in frame.weeklyBoss.gate.warnings.values()
                )
            cues[idx] = t
            commands[idx] = max(t + response + delay, impacts[idx] - 22)
        tick = t + 1
        if not idle and tick in commands.values():
            engine.C.action(s, "jump")
            held = tick + 24
        before = a.hp
        engine.step(s, jump=tick <= held)
        if a.hp < before:
            hits.append([tick, before - a.hp])
    assert len(cues) == 3
    return dict(
        x=x,
        reaction=response,
        delay=delay,
        idle=idle,
        cues=list(cues.values()),
        jumps=[] if idle else list(commands.values()),
        hits=hits,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--old", action="store_true")
    args = p.parse_args()
    if args.packed:
        ctx, vm = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    cells = [
        cast_trial(x, r, d, idle, args.old)
        for x in (40, 100, 200, 360, 480, 600, 760, 860, 920)
        for r, d, idle in [(0, 0, True)]
        + [(r, d, False) for r in (15, 24) for d in (0, 15, 30)]
    ]
    floor = [cast_trial(x, 24, 30, False, args.old) for x in range(40, 921, 10)]
    windows = [
        jump_trial(480, i, impact - (60 if i < 2 else 64) + delta, 24, 30)
        for i, impact in enumerate((72, 132, 204))
        for delta in (0, 1)
    ]
    result = dict(cells=cells, floor=floor, lateJumpControl=windows)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(result, separators=(",", ":")) + "\n")
    print(
        [sum(not row["hits"] for row in lst) for lst in [cells, floor]],
        [(v["step"], v["action"], v["hits"]) for v in windows],
    )
