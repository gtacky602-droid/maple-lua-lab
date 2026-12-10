"""Track individual ice ring and pillar warnings, one decision per new drawn band."""

import json
from pathlib import Path
from audit_boss_reaction_routes import C, LEVELS, step
from audit_surveyor_pendulum_inputs import CONDITIONS


def run(key, x, r, d, method):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, LEVELS[143]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "sumeru-hub")
    C.enterStoryNode(s, "sumeru-heretic-lattice")
    w, spec = C.currentWeeklyBoss(s)
    w.cast, w.rest, w.form, w.firstTrial = None, 0, 1 if key == "WH08" else 2, False
    w.index = (
        list((spec.p1Order if key == "WH08" else spec.p2Order).values()).index(key) + 1
    )
    a = s.actors[1]
    a.x, a.y, a.ground, a.inv = x, 480, True, 0
    s.actors[2].hp = 0
    step(s)
    c = w.cast
    assert c.key == key
    starts = [max(c.move.locks[1], z[1] - 85) for z in c.move.windows.values()]
    seen = set()
    commands = {}
    hits = []
    cues = []
    target = None
    for t in range(c.move.recovery):
        if t in starts:
            frame = C.frame(s, "rect", "standard")
            zones = [
                v
                for v in frame.weeklyBoss.heretic.warnings.values()
                if not v.active and (v.lo, v.hi) not in seen
            ]
            assert zones and any(
                g.kind == "rect" and g.opacity == 0.53 and g.color == zones[0].color
                for g in frame.draws.values()
            )
            active = next((z for z in zones if z.lo <= a.x <= z.hi), None)
            if active:
                options = [
                    v for v in (active.lo - 12, active.hi + 12) if 20 <= v <= 940
                ]
                if not options:
                    raise AssertionError((x, t, active.lo, active.hi))
                goal = min(options, key=lambda p: abs(p - a.x))
            else:
                goal = a.x
            commands[t + r + d] = goal
            cues.append(
                dict(
                    t=t,
                    lo=[z.lo for z in zones],
                    hi=[z.hi for z in zones],
                    goal=round(goal, 2),
                )
            )
            seen.update((z.lo, z.hi) for z in zones)
        if method != "idle" and t in commands:
            target = commands[t]
        if (
            method == "dodge"
            and target is not None
            and t - 1 in commands
            and abs(a.x - target) > 4
            and (a.cd.dodge or 0) <= 0
        ):
            C.action(s, "dodge")
        hp = a.hp
        step(
            s,
            left=target is not None and a.x > target + 2,
            right=target is not None and a.x < target - 2,
        )
        if hp > a.hp:
            hits.append([t + 1, hp - a.hp, round(a.x, 2)])
    return dict(key=key, x=x, reaction=r, delay=d, route=method, cues=cues, hits=hits)


if __name__ == "__main__":
    from argparse import ArgumentParser

    p = ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--floor-grid", action="store_true")
    a = p.parse_args()
    if a.packed:
        import audit_boss_reaction_routes as engine
        from audit_capitano_close_timing import packed_runtime

        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        C = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
    starts = (
        range(20, 941, 10)
        if a.floor_grid
        else (
            20,
            40,
            65,
            80,
            100,
            120,
            157,
            194,
            251,
            350,
            480,
            610,
            709,
            766,
            803,
            840,
            880,
            895,
            920,
            940,
        )
    )
    conditions = [(24, 30)] if a.floor_grid else CONDITIONS
    rows = [
        run(k, x, r, d, m)
        for k in ("WH08", "WH12")
        for x in starts
        for m, r, d in [("idle", 0, 0)]
        + [(m, r, d) for m in ("walk", "dodge") for r, d in conditions]
    ]
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
    for k in ("WH08", "WH12"):
        group = [v for v in rows if v["key"] == k and v["route"] != "idle"]
        cases = {(v["x"], v["reaction"], v["delay"]) for v in group}
        safe = {(v["x"], v["reaction"], v["delay"]) for v in group if not v["hits"]}
        print(k, len(safe), len(cases), sorted(cases - safe))
        assert len(cases) == len(starts) * len(conditions)
        assert cases == safe, f"{k}: no damage-free route for {cases - safe}"
        assert all(not v["hits"] for v in group if v["route"] == "dodge")
        assert any(v["hits"] for v in rows if v["key"] == k and v["route"] == "idle")
