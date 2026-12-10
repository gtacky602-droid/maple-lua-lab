"""Replay the single and triple eye detonations with live input and cue-based exits."""

from argparse import ArgumentParser
import json
from pathlib import Path
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from audit_surveyor_pendulum_inputs import CONDITIONS


def setup(key, x):
    core = engine.C
    s = core.new(12)
    core.action(s, "story_start")
    core.grantExp(s, engine.LEVELS[47]["maple_reference_total_exp_to_reach"], "quest")
    core.enterStoryNode(s, "inazuma-town")
    core.enterStoryNode(s, "raiden-thunder-echo-arena")
    w, spec = core.currentWeeklyBoss(s)
    a = s.actors[1]
    s.actors[2].hp = 0
    a.x, a.y, a.vy, a.ground, a.inv = x, 480, 0, True, 0
    w.weapon = 1 if key in spec.normalOrders[1].values() else 2
    w.rest = 0
    w.normalIndex[w.weapon] = list(spec.normalOrders[w.weapon].values()).index(key) + 1
    engine.step(s)
    assert w.cast.key == key
    return s, w, spec, a


def run(key, x, r, d, mode):
    core = engine.C
    s, w, spec, a = setup(key, x)
    c = w.cast
    first = None
    goal = x
    active = None
    hits = []
    views = []
    charges = []
    hp = a.hp
    detonation = None
    while w.cast and c.t < 372:
        if c.t == c.move.locks[1]:
            f = core.frame(s, "rect", "standard")
            targets = list(f.weeklyBoss.targets.values())
            assert len(targets) == (3 if key.endswith("triple") else 1)
            assert sum(
                v.kind == "rect" and v.w == 176 and v.h == 3 and v.color == "#f4e9ff"
                for v in f.draws.values()
            ) >= len(targets)
            first = c.t
            views = [v.x for v in targets]
            active = next((o for o in targets if abs(o.x - x) <= 88), None)
            if active:
                if mode == "break":
                    goal = active.x - 38 if x <= active.x else active.x + 38
                else:
                    goal = min(
                        (v for v in (active.x - 100, active.x + 100) if 20 <= v <= 940),
                        key=lambda p: abs(x - p),
                    )
        moving = (
            mode != "idle"
            and first is not None
            and c.t >= first + r + d
            and active is not None
        )
        dx = goal - a.x
        attack = False
        if moving and mode == "break" and abs(active.x - a.x) <= 56:
            facing = 1 if active.x >= a.x else -1
            if abs(active.x - a.x) < 4:
                facing = a.dir
            if a.dir != facing:
                dx = facing * 5
            else:
                dx, attack = 0, True
        engine.step(
            s, left=moving and dx < -2, right=moving and dx > 2, attack=bool(attack)
        )
        if active and mode == "break":
            obj = next((e for e in w.objects.values() if e.x == active.x), None)
            if obj and (not charges or charges[-1][1] != obj.charges):
                charges.append([c.t, obj.charges])
            elif (
                not obj
                and c.eyes == 0
                and c.downUntil
                and charges
                and charges[-1][1] != 0
            ):
                charges.append([c.t, 0])
        if c.t == 360:
            detonation = [e.index for e in w.objects.values() if e.hp > 0]
        if a.hp < hp:
            hits.append([c.t, hp - a.hp])
            hp = a.hp
    return dict(
        key=key,
        x=x,
        reaction=r,
        delay=d,
        mode=mode,
        cue=first,
        eyes=views,
        liveAtDetonation=detonation,
        charges=charges,
        hits=hits,
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    a = p.parse_args()
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    rows = [
        run(k, x, r, d, m)
        for k in ("WR05", "WR05.triple")
        for x in (
            20,
            105,
            160,
            192,
            225,
            285,
            405,
            450,
            480,
            510,
            560,
            690,
            735,
            768,
            805,
            850,
            940,
        )
        for r, d, m in [(0, 0, "idle")] + [(r, d, "walk") for r, d in CONDITIONS]
    ]
    rows += [
        run(key, x, r, d, "break")
        for key, starts in [("WR05", (480,)), ("WR05.triple", (192, 480, 768))]
        for x in starts
        for r, d in CONDITIONS
    ]
    for v in rows:
        if v["mode"] == "break":
            assert v["charges"][-1][1] == 0 and not v["hits"], v
            if v["key"] == "WR05.triple":
                removed = v["eyes"].index(v["x"]) + 1
                assert v["liveAtDetonation"] == [
                    n for n in (1, 2, 3) if n != removed
                ], v
    assert all(not v["hits"] for v in rows if v["mode"] == "walk")
    assert all(
        bool(v["hits"]) == any(abs(v["x"] - x) <= 88 for x in v["eyes"])
        for v in rows
        if v["mode"] == "idle"
    )
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
    print(len(rows), "eyes trials")
