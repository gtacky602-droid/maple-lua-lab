"""Replay the Heretic's three first-form projectiles from visible warnings."""

import json
from argparse import ArgumentParser
from pathlib import Path
from audit_boss_reaction_routes import C, LEVELS, step

COLORS = {"WH02": "#ff9561", "WH03": "#c8afff", "WH09": "#a5edf8"}
GEAR_LEVEL_INDEX = 143
CONDITIONS = [(r, d) for r in (15, 24) for d in (0, 15, 30)]


def run(key, offset, reaction, delay, route, capture=None):
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(
        s, LEVELS[GEAR_LEVEL_INDEX]["maple_reference_total_exp_to_reach"], "quest"
    )
    C.enterStoryNode(s, "sumeru-hub")
    C.enterStoryNode(s, "sumeru-heretic-lattice")
    w, spec = C.currentWeeklyBoss(s)
    w.cast, w.rest, w.form, w.firstTrial = None, 0, 1, False
    w.index = list(spec.p1Order.values()).index(key) + 1
    a = s.actors[1]
    a.x, a.y, a.ground, a.inv = w.primary.x + offset, 480, True, 0
    s.actors[2].hp = 0
    step(s)
    c = w.cast
    assert c.key == key
    hp0 = a.hp
    hits = []
    cues = []
    due = target = None
    # The second ice wave changes both its origin and direction after teleport.
    groups = 2 if key == "WH09" else 1
    first_shots = list(c.move.shots[1].spawn_ticks.values())
    lead = c.move.shotWarningTicks or 48
    for tick in range(c.move.total - 1):
        want = len(cues) < groups and tick >= first_shots[len(cues)] - lead - 1
        if want:
            view = C.frame(s, "rect", "standard")
            warnings = [
                z
                for z in view.weeklyBoss.heretic.warnings.values()
                if z.color == COLORS[key]
            ]
            if warnings:
                z = warnings[0]
                assert any(
                    d.kind == "rect" and d.color == z.color and d.opacity == 0.53
                    for d in view.draws.values()
                )
                # Rear of the directional band; for the targeted bolt cross away from its marked center.
                if route.startswith("ledge"):
                    ledges = [p for p in s.platforms.values() if p.y < 480]
                    dest = min(
                        (p.x + p.w / 2 for p in ledges), key=lambda x: abs(x - a.x)
                    )
                elif key == "WH03":
                    dest = spec.board.left if a.x <= w.primary.x else spec.board.right
                else:
                    dest = w.primary.x + (
                        -50 if (z.lo + z.hi) / 2 > w.primary.x else 50
                    )
                due = tick + reaction + delay
                cues.append(
                    dict(
                        t=tick, due=due, lo=z.lo, hi=z.hi, origin=w.primary.x, dest=dest
                    )
                )
        if (
            capture
            and cues
            and tick in (cues[0]["t"], first_shots[0], first_shots[0] + 8)
        ):
            capture(s, key, tick, a.hp)
        if route != "idle" and due == tick:
            target = cues[-1]["dest"]
        if route in ("dodge", "ledge_dodge") and target is not None and tick == due + 1:
            C.action(s, "dodge")
        jump = (
            route.startswith("ledge")
            and target is not None
            and a.y > 340
            and abs(a.x - target) < 170
        )
        if jump and a.ground:
            C.action(s, "jump")
        previous = a.hp
        step(
            s,
            left=target is not None and a.x > target + 2,
            right=target is not None and a.x < target - 2,
            jump=jump,
        )
        if a.hp < previous:
            hits.append([tick + 1, previous - a.hp, round(a.x, 2)])
    assert len(cues) == groups, (key, offset, cues)
    return dict(
        key=key,
        offset=offset,
        route=route,
        reaction=reaction,
        delay=delay,
        cues=cues,
        hpBefore=hp0,
        hpAfter=a.hp,
        hits=hits,
    )


def capture_examples(ctx, out):
    from PIL import Image, ImageDraw
    from measure_canopy_native_cleanup import to_image

    panel = Image.new("RGB", (3 * 480, 3 * 204), "#242938")
    labels = ImageDraw.Draw(panel)
    for j, key in enumerate(COLORS):
        index = 0

        def add(state, key, t, hp):
            nonlocal index
            frame = ctx.C.frame(state, "sprite", "h64c32")
            shot = to_image(ctx.raster(frame, 640, 360), 640)
            crop = shot.crop((240, 305, 720, 493)).convert("RGB")
            panel.paste(crop, (480 * index, 204 * j + 16))
            labels.text(
                (480 * index + 2, 204 * j), f"{key}  t{t}  HP {hp}", fill="white"
            )
            index += 1

        run(key, -40, 24, 30, "idle", add)
        assert index == 3
    panel.save(out)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--small", action="store_true")
    p.add_argument("--packed", type=Path)
    p.add_argument(
        "--floor-grid",
        action="store_true",
        help="Ground starts every 20px, including both board edges, at maximum latency",
    )
    p.add_argument("--capture", action="store_true")
    a = p.parse_args()
    if a.packed:
        from audit_capitano_close_timing import packed_runtime
        import audit_boss_reaction_routes as engine

        ctx, lua = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        C = engine.C = ctx.C
        engine.L, engine.empty = lua, lua.table()
    if a.capture:
        if not a.packed:
            p.error("--capture requires --packed")
        capture_examples(ctx, a.output)
        raise SystemExit
    offsets = (
        range(-440, 441, 20)
        if a.floor_grid
        else ((-40, 40) if a.small else (-320, -120, -60, -20, -1, 1, 20, 60, 120, 320))
    )
    rows = []
    for key in COLORS:
        for off in offsets:
            for route, r, d in [("idle", 0, 0)] + [
                (p, r, d)
                for p in ("walk", "dodge", "ledge", "ledge_dodge")
                for r, d in ([(24, 30)] if a.small or a.floor_grid else CONDITIONS)
            ]:
                rows.append(run(key, off, r, d, route))
    a.output.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")
    from collections import Counter

    print(Counter((v["key"], v["route"], bool(v["hits"])) for v in rows))
