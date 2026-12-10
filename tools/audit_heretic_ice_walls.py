"""Respond to the two moving ice walls on the ordinary ground or upper ledges."""

import json
from pathlib import Path
from audit_boss_reaction_routes import C, LEVELS, step
from audit_surveyor_pendulum_inputs import CONDITIONS


def run(x, route, r, d, first=None, capture=None):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, LEVELS[143]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "sumeru-hub")
    C.enterStoryNode(s, "sumeru-heretic-lattice")
    w, spec = C.currentWeeklyBoss(s)
    w.cast, w.rest, w.form, w.firstTrial = None, 0, 1, False
    w.index = list(spec.p1Order.values()).index("WH07") + 1
    a = s.actors[1]
    a.x, a.y, a.ground, a.inv = x, 480, True, 0
    s.actors[2].hp = 0
    step(s)
    c = w.cast
    assert c.key == "WH07"
    if first is not None:
        import audit_boss_reaction_routes as engine

        c.move = engine.L.table_from(dict(c.move.items()))
        c.move.wallWarningStart = first
    target = cue = None
    hits = []
    for t in range(c.move.total - 1):
        if cue is None and t >= (c.move.wallWarningStart or 90) - 1:
            frame = C.frame(s, "rect", "standard")
            warning = [
                z
                for z in frame.weeklyBoss.heretic.warnings.values()
                if z.color == "#a5edf8"
            ]
            if warning:
                assert len(warning) == 2 and any(
                    v.kind == "rect" and v.color == "#a5edf8" and v.opacity == 0.53
                    for v in frame.draws.values()
                )
                cue = t
                if route == "ledge":
                    dest = min(
                        [p.x + p.w / 2 for p in s.platforms.values() if p.y < 480],
                        key=lambda pos: abs(a.x - pos),
                    )
                else:
                    dest = 20 if x < 480 else 940
        if (
            capture
            and cue is not None
            and t in (cue, cue + r + d, c.move.windows[1][1])
        ):
            capture(s, t, a.hp)
        if route != "idle" and cue is not None and t == cue + r + d:
            target = dest
        if route == "dodge" and cue is not None and t == cue + r + d + 1:
            C.action(s, "dodge")
        jump = (
            route == "ledge"
            and target is not None
            and a.y > 340
            and abs(a.x - target) < 172
        )
        if jump and a.ground:
            C.action(s, "jump")
        hp = a.hp
        step(
            s,
            left=target is not None and a.x > target + 1,
            right=target is not None and a.x < target - 1,
            jump=jump,
        )
        if a.hp < hp:
            hits.append([t + 1, hp - a.hp, round(a.x, 2), round(a.y, 2)])
    return dict(x=x, route=route, reaction=r, delay=d, cue=cue, hits=hits)


if __name__ == "__main__":
    from argparse import ArgumentParser

    p = ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--floor-grid", action="store_true")
    p.add_argument("--minimum", action="store_true")
    p.add_argument("--capture", action="store_true")
    a = p.parse_args()
    if a.packed:
        from audit_capitano_close_timing import packed_runtime
        import audit_boss_reaction_routes as engine

        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        C = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
    if a.capture:
        from PIL import Image, ImageDraw
        from measure_canopy_native_cleanup import to_image

        panel = Image.new("RGB", (900, 180), "#202737")
        titles = ImageDraw.Draw(panel)
        samples = []

        def snap(state, t, hp):
            i = len(samples)
            samples.append(t)
            frame = C.frame(state, "sprite", "h64c32")
            panel.paste(
                to_image(ctx.raster(frame, 640, 360), 640)
                .crop((0, 330, 300, 493))
                .convert("RGB"),
                (i * 300, 17),
            )
            titles.text((i * 300 + 3, 2), f"WH07 x52 t{t} HP {hp}", fill="white")

        run(52, "walk", 24, 30, capture=snap)
        assert len(samples) == 3
        panel.save(a.out)
        raise SystemExit
    if a.minimum:
        rows = [run(x, "walk", 24, 30, t) for t in range(83, 91) for x in (52, 908)]
        assert all(bool(v["hits"]) == (v["cue"] > 83) for v in rows)
    else:
        starts = (
            range(20, 941, 10)
            if a.floor_grid
            else (
                20,
                28,
                40,
                52,
                52.5,
                65,
                120,
                300,
                480,
                660,
                840,
                895,
                907.5,
                908,
                920,
                932,
                940,
            )
        )
        conditions = [(24, 30)] if a.floor_grid else CONDITIONS
        rows = [
            run(x, m, r, d)
            for x in starts
            for m, r, d in [("idle", 0, 0)]
            + [(m, r, d) for m in ("walk", "dodge", "ledge") for r, d in conditions]
        ]
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
