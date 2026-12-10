"""Follow the displayed Azhdaha safe lane or the outer edge of the falling ice."""

from pathlib import Path
from audit_boss_reaction_routes import C, LEVELS, step
import json


def run(element, x, r, d, route, legacy=False):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, LEVELS[31]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "liyue-harbor")
    C.enterStoryNode(s, "azhdaha-dragon-seal-arena")
    w, spec = C.currentWeeklyBoss(s)
    w.form = 3
    w.pair[1], w.pair[2] = "pyro", element
    w.rest = 0
    w.index = list(spec.orders[3].values()).index("WZ12") + 1
    a = s.actors[1]
    s.actors[2].hp = 0
    a.x, a.y, a.vy, a.ground, a.inv = x, 480, 0, True, 0
    step(s)
    c = w.cast
    assert c.id == "WZ12" and c.element == element
    trial = []
    hits = []
    queue = {}
    dodges = {}
    commands = []
    go = lastInput = dest = scheduled = None
    times = (
        ((120, 240, 360) if legacy else (60, 192, 312))
        if element == "electro"
        else (120, 144, 240, 264, 360, 384)
    )
    for t in range(c.move.recovery):
        if t in times:
            f = C.frame(s, "rect", "standard")
            if element == "electro":
                cue = f.weeklyBoss.safeLaneCue
                if legacy:
                    assert cue is None
                    lane = f.weeklyBoss.safeLane
                    ticks = 60  # authored time from the old visible marker to impact
                else:
                    lane, ticks = cue.lane, cue.ticks
                assert any(
                    g.kind == "rect" and g.color == "#7bdabe" for g in f.draws.values()
                )
                width = spec.width / 3
                lo, hi = (lane - 1) * width + 12, lane * width - 12
                dest = hi if lane < 3 else lo
                scheduled = t + ticks
            else:
                boxes = [
                    (g.x + s.camera, g.x + s.camera + g.w)
                    for g in f.draws.values()
                    if g.kind == "rect" and g.color == "#fff0b6" and g.h >= 100
                ]
                assert boxes
                lo, hi = min(z[0] for z in boxes), max(z[1] for z in boxes)
                options = [v for v in (lo - 16, hi + 16) if 20 <= v <= spec.width - 20]
                dest = (
                    options[0 if route == "reverse" else -1]
                    if lo - 9 <= a.x <= hi + 9
                    else a.x
                )
                scheduled = None
            if route == "locked" and element == "cryo":
                if t in (144, 264, 384):
                    queue[t + r + d] = dest
            elif element == "electro" or not trial or round(dest) != trial[-1][1]:
                queue[t + r + d] = dest
            trial.append([t, round(dest), scheduled])
        if route != "idle" and t in queue:
            go = queue[t]
            lastInput = t
            commands.append(["walk", t - d, t, round(go, 1)])
        if (
            route == "dodge"
            and element == "electro"
            and scheduled is not None
            and t == scheduled - 12 - d
        ):
            future = a.x if go is None else min(max(go, a.x - 3.5 * d), a.x + 3.5 * d)
            if not lo <= future <= hi:
                for delta in range(4):
                    dodges[t + d + delta] = t + delta
        if route in ("dodge", "locked") and element == "cryo" and t + d - 1 in queue:
            when = t + d
            if abs(a.x - queue[when - 1]) > 32:
                dodges[when] = t
        if (
            route in ("timed", "reverse")
            and element == "cryo"
            and t + d in tuple(cue + 55 for cue in (120, 240, 360))
        ):
            for delta in range(6):
                dodges[t + d + delta] = t + delta
        if t in dodges and (a.cd.dodge or 0) <= 0 and go is not None:
            C.action(s, "dodge")
            commands.append(["dodge", dodges[t], t])
        hp = a.hp
        step(
            s,
            left=go is not None and a.x > go + 2,
            right=go is not None and a.x < go - 2,
        )
        if a.hp < hp:
            hits.append(
                [
                    t + 1,
                    hp - a.hp,
                    round(a.x),
                    [v.kind for v in s.events.values() if abs(v.t - s.t) < 0.03],
                ]
            )
    return dict(
        element=element,
        x=x,
        reaction=r,
        delay=d,
        route=route,
        cues=trial,
        commands=commands,
        hits=hits,
    )


if __name__ == "__main__":
    from argparse import ArgumentParser

    p = ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--floor-grid", action="store_true")
    p.add_argument(
        "--retry-cryo",
        action="store_true",
        help="Try the opposite visible edge at the nine floor starts where the first strategies took damage.",
    )
    p.add_argument(
        "--legacy",
        action="store_true",
        help="Use only the later safe-lane cue visible in R479 and earlier.",
    )
    a = p.parse_args()
    if a.packed:
        import audit_boss_reaction_routes as engine
        from audit_capitano_close_timing import packed_runtime

        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        C = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
    if a.retry_cryo:
        rows = [
            run("cryo", x, 24, 30, "reverse", a.legacy) for x in range(540, 701, 20)
        ]
        assert all(not v["hits"] for v in rows)
        assert all(t[2] - t[1] == v["delay"] for v in rows for t in v["commands"])
        a.out.write_text(
            json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8"
        )
        raise SystemExit
    offsets = (
        list(range(20, 1037, 20)) + [1036]
        if a.floor_grid
        else (20, 56, 176, 278, 352, 480, 528, 704, 800, 996, 1036)
    )
    durations = (
        [(24, 30)] if a.floor_grid else [(r, d) for r in (15, 24) for d in (0, 15, 30)]
    )
    rows = [
        run(e, x, r, d, m, a.legacy)
        for e in ("electro", "cryo")
        for x in offsets
        for m, r, d in [("idle", 0, 0)]
        + [
            (m, r, d)
            for m in (
                ("walk", "dodge", "timed", "locked")
                if e == "cryo"
                else ("walk", "dodge")
            )
            for r, d in durations
        ]
    ]
    assert all(t[2] - t[1] == v["delay"] for v in rows for t in v["commands"])
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
    for e in ("electro", "cryo"):
        rr = [v for v in rows if v["element"] == e and v["route"] != "idle"]
        cells = {(v["x"], v["reaction"], v["delay"]) for v in rr}
        ok = {(v["x"], v["reaction"], v["delay"]) for v in rr if not v["hits"]}
        print(e, len(ok), len(cells), sorted(cells - ok))
