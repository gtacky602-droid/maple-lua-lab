"""Replay both pendulums from the visible floor outline with normal directional input."""

from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import json

from audit_boss_reaction_routes import C, LEVELS, ROOT, step

CONDITIONS = [(r, d) for r in (15, 24) for d in (0, 15, 30)]


def trial(move, offset, route, reaction, delay, first=None, capture=None):
    state = C.new(12)
    C.action(state, "story_start")
    C.grantExp(state, LEVELS[29]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(state, "liyue-harbor")
    C.action(state, "story_accept:surveyor-inspection")
    C.enterStoryNode(state, "tide-calibration-hall")
    slot = state.weeklySlots["original-tide-surveyor"]
    slot.intro, slot.transition, slot.stage, slot.sequence = (
        0,
        0,
        2,
        1 if move == "TS04" else 2,
    )
    actor = state.actors[1]
    actor.x, actor.y, actor.vy, actor.inv, actor.ground = (
        slot.primary.x + offset,
        480,
        0,
        0,
        True,
    )
    state.actors[2].hp = 0
    step(state)
    cast = slot.cast
    assert cast.move.id == move
    policy, recover, total = cast.move.warning, cast.move.recover, cast.move.total
    try:
        if first is not None:
            gap = first - cast.zones[1].at
            for z in cast.zones.values():
                z.at, z.untilTick = z.at + gap, z.untilTick + gap
            cast.move.warning, cast.move.recover, cast.move.total = (
                policy + gap,
                recover + gap,
                total + gap,
            )
        scene = C.frame(state, "rect", "standard")
        zone = scene.weeklyBoss.zones[1]
        assert not zone.active and any(
            draw.kind == "rect"
            and draw.color == "#ffc55f26"
            and draw.x == zone.left
            and draw.w == zone.right - zone.left
            for draw in scene.draws.values()
        )
        start = cast.tick
        impact = cast.zones[1].at
        initial = actor.hp
        direction = -1 if actor.x - zone.left < zone.right - actor.x else 1
        hits = []
        for tick in range(start, cast.move.recover):
            if capture and tick in (start, start + reaction + delay, impact):
                capture(state, move, tick, actor.hp)
            active = route != "idle" and tick >= start + reaction + delay
            # One frame sets the facing through standard directional movement before pressing dodge.
            if route == "dodge" and tick == start + reaction + delay + 1:
                C.action(state, "dodge")
            previous = actor.hp
            step(
                state, left=active and direction == -1, right=active and direction == 1
            )
            if actor.hp < previous:
                hits.append([tick + 1, previous - actor.hp, round(actor.x, 2)])
        return dict(
            move=move,
            offset=offset,
            route=route,
            reaction=reaction,
            delay=delay,
            cue=start,
            impact=impact,
            zone=[zone.left, zone.right],
            direction=direction,
            hpBefore=initial,
            hpAfter=actor.hp,
            hits=hits,
        )
    finally:
        cast.move.warning, cast.move.recover, cast.move.total = policy, recover, total


def run(output, first=None):
    results = []
    for move in ("TS04", "TS05"):
        # Include the center of the hazard where the nearest safe edge is farthest.
        danger = 176 if move == "TS04" else 195
        offsets = sorted(
            {
                sign * v
                for sign in (-1, 1)
                for v in {
                    1,
                    20,
                    40,
                    80,
                    danger / 2,
                    danger // 2,
                    (danger + 1) // 2,
                    120,
                    160,
                    danger,
                }
            }
        )
        for off in offsets:
            for route, r, d in [("idle", 0, 0)] + [
                (route, r, d) for route in ("walk", "dodge") for r, d in CONDITIONS
            ]:
                results.append(trial(move, off, route, r, d, first))
    assert all(row["hits"] for row in results if row["route"] == "idle")
    print(Counter((r["move"], r["route"], bool(r["hits"])) for r in results))
    output.write_text(
        json.dumps(results, separators=(",", ":")) + "\n", encoding="utf8"
    )


def verify_minimum(output):
    rows = []
    for key, threshold, center in (("TS04", 87, 88), ("TS05", 90, 97.5)):
        for first in range(48, threshold + 1):
            for sign in (-1, 1):
                row = trial(key, sign * center, "walk", 24, 30, first)
                assert bool(row["hits"]) == (first < threshold), row
                rows.append(row)
    output.write_text(json.dumps(rows, separators=(",", ":")) + "\n", encoding="utf8")


def capture_examples(ctx, output):
    from PIL import Image, ImageDraw
    from measure_canopy_native_cleanup import to_image

    panel = Image.new("RGB", (3 * 400, 2 * 166), "#232735")
    labels = ImageDraw.Draw(panel)
    for j, (key, offset) in enumerate((("TS04", 88), ("TS05", 97.5))):
        count = 0

        def capture(state, move, tick, hp):
            nonlocal count
            frame = ctx.C.frame(state, "sprite", "h64c32")
            image = to_image(ctx.raster(frame, 640, 360), 640)
            x = round(
                state.weeklySlots["original-tide-surveyor"].primary.x - state.camera
            )
            pic = image.crop((x - 140, 335, x + 260, 485)).convert("RGB")
            panel.paste(pic, (count * 400, j * 166 + 16))
            labels.text(
                (count * 400 + 3, j * 166), f"{move}  t{tick}  HP {hp}", fill="white"
            )
            count += 1

        trial(key, offset, "walk", 24, 30, capture=capture)
        assert count == 3
    panel.save(output)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--first", type=int)
    p.add_argument(
        "--packed", type=Path, help="Measure the byte-verified scripts in this stage"
    )
    p.add_argument("--minimum", action="store_true")
    p.add_argument("--capture", action="store_true")
    args = p.parse_args()
    if args.packed:
        import audit_boss_reaction_routes as engine
        from audit_capitano_close_timing import packed_runtime

        ctx, lua = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        C = engine.C = ctx.C
        engine.L, engine.empty = lua, lua.table()
    if args.capture:
        if not args.packed:
            p.error("--capture requires --packed")
        capture_examples(ctx, args.output)
    elif args.minimum:
        verify_minimum(args.output)
    else:
        run(args.output, args.first)
