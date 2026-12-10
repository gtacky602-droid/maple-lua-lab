"""Measure both TS06 columns, including the arena edges where the lock is clamped."""

import json
from audit_boss_reaction_routes import C, LEVELS, step
from audit_surveyor_pendulum_inputs import CONDITIONS
from pathlib import Path


def run(x, r, d, route, first=None, capture=None, key="TS06"):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, LEVELS[29]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "liyue-harbor")
    C.action(s, "story_accept:surveyor-inspection")
    C.enterStoryNode(s, "tide-calibration-hall")
    w = s.weeklySlots["original-tide-surveyor"]
    w.intro, w.transition, w.stage, w.sequence = 0, 0, 2 if key == "TS06" else 3, 3
    a = s.actors[1]
    a.x, a.y, a.ground, a.inv = x, 480, True, 0
    s.actors[2].hp = 0
    step(s)
    cast = w.cast
    assert key in ("TS06", "TS09") and cast.move.id == key
    if first is not None:
        # Copy the cast card for the boundary search so the underlying spec stays unchanged.
        import audit_boss_reaction_routes as engine

        base = cast.move
        cast.move = engine.L.table_from(dict(base.items()))
        gap = first - cast.zones[1].at
        cast.move.warning, cast.move.recover = base.warning + gap, base.recover + gap
        for z in cast.zones.values():
            z.at, z.untilTick = z.at + gap, z.untilTick + gap
    cues = []
    hits = []
    target = due = None
    for t in range(cast.tick, cast.move.recover):
        if len(cues) < len(cast.zones) and (
            len(cues) == 0 or t >= cast.zones[len(cues) + 1].at - cast.move.warning
        ):
            frame = C.frame(s, "rect", "standard")
            for z in frame.weeklyBoss.zones.values():
                if z.active or any(v["lo"] == z.left for v in cues):
                    continue
                assert any(
                    v.kind == "rect" and v.color == "#ffc55f26" and v.x == z.left
                    for v in frame.draws.values()
                )
                inside = z.left - 10 < a.x < z.right + 10
                exits = [
                    edge for edge in (z.left - 22, z.right + 22) if 20 <= edge <= 940
                ]
                dest = min(exits, key=lambda edge: abs(edge - a.x))
                cues.append(dict(cue=t, lo=z.left, hi=z.right, inZone=inside))
                if inside:
                    due = t + r + d
                    pending = dest
        if capture and t in (1, 55, cast.zones[1].at):
            capture(s, t, a.hp)
        if route != "idle" and t == due:
            target = pending
        if route == "dodge" and due is not None and t == due + 1:
            C.action(s, "dodge")
        before = a.hp
        step(
            s,
            left=target is not None and a.x > target + 2,
            right=target is not None and a.x < target - 2,
        )
        if a.hp < before:
            hits.append([t + 1, before - a.hp, round(a.x, 2)])
    assert len(cues) == len(cast.zones)
    return dict(
        x=x,
        route=route,
        reaction=r,
        delay=d,
        firstImpact=cast.zones[1].at,
        secondImpact=cast.zones[len(cast.zones)].at,
        cues=cues,
        hits=hits,
    )


if __name__ == "__main__":
    from argparse import ArgumentParser

    p = ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--minimum", action="store_true")
    p.add_argument("--capture", action="store_true")
    p.add_argument("--move", choices=["TS06", "TS09"], default="TS06")
    p.add_argument("--floor-grid", action="store_true")
    a = p.parse_args()
    if a.move == "TS09" and (a.minimum or a.capture):
        p.error("The boundary scan and edge screenshot apply to TS06.")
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
        labels = ImageDraw.Draw(panel)
        samples = []

        def snap(s, t, hp):
            i = len(samples)
            samples.append(t)
            frame = C.frame(s, "sprite", "h64c32")
            pic = (
                to_image(ctx.raster(frame, 640, 360), 640)
                .crop((0, 330, 300, 493))
                .convert("RGB")
            )
            panel.paste(pic, (300 * i, 17))
            labels.text((300 * i + 3, 1), f"TS06  x20  t{t}  HP {hp}", fill="white")

        run(20, 24, 30, "walk", capture=snap)
        assert len(samples) == 3
        panel.save(a.out)
        raise SystemExit
    if a.minimum:
        rows = []
        for t in range(54, 100):
            pair = [run(x, 24, 30, "walk", t) for x in (20, 940)]
            rows.extend(pair)
            if all(not v["hits"] for v in pair):
                print("minimum", t)
                break
        else:
            raise AssertionError("no minimum in search window")
    else:
        starts = (
            20,
            21,
            30,
            40,
            65,
            90,
            114,
            115,
            116,
            117,
            160,
            480,
            800,
            843,
            844,
            845,
            846,
            870,
            895,
            920,
            930,
            939,
            940,
        )
        if a.move == "TS09":
            starts = (
                20,
                55,
                65,
                95,
                195,
                275,
                325,
                335,
                355,
                380,
                480,
                580,
                605,
                625,
                635,
                765,
                865,
                895,
                905,
                940,
            )
        if a.floor_grid:
            starts = range(20, 941, 10)
        conditions = [(24, 30)] if a.floor_grid else CONDITIONS
        rows = [
            run(x, r, d, method, key=a.move)
            for x in starts
            for method, r, d in [("idle", 0, 0)]
            + [(m, r, d) for m in ("walk", "dodge") for r, d in conditions]
        ]
        from collections import Counter

        print(Counter((v["route"], bool(v["hits"])) for v in rows))
    if a.move == "TS09":
        routes = [row for row in rows if row["route"] == "dodge"]
        assert len(routes) == (93 if a.floor_grid else 120) and all(
            not row["hits"] for row in routes
        )
        assert any(row["hits"] for row in rows if row["route"] == "idle")
    a.out.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
