"""Compare WT01 world-pixel masks from live damage calls and the composed world draw list."""

from argparse import ArgumentParser
from pathlib import Path
import json, gzip
import numpy as np
from PIL import Image
import audit_gate_king_steps as steps
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from audit_raiden_arm_geometry import raster, enclosed_region, check_enclosure_controls


def measure(x, out, case, read_events, moves, key="WT01"):
    s, w, spec, actor = steps.setup(x, key)
    read_events()
    probes = []
    cast = w.cast
    timeline = []
    bad = []
    missmax = extramax = active = 0
    starts = {}
    last = set()
    duration = cast.move.total
    windows = [list(v.values()) for v in cast.move.windows.values()]
    atlas = Image.new("RGB", (1200, ((duration + 7) // 8) * 27))
    for t in range(duration):
        if t:
            engine.step(s)
        values = read_events()
        truth = [list(b.values()) for b in values.values()]
        frame = engine.C.frame(s, "rect", "standard")
        zone_draw = []
        live_parts = []
        cues = []
        draw = list(frame.draws.values())
        for i, d in enumerate(draw):
            if d.kind != "rect":
                continue
            if d.color in ("#ff865c", "#ffdd83") and i + 3 < len(draw):
                if d.h != 2 or d.w < 10:
                    continue
                quads = draw[i : i + 4]
                if not (quads[1].h == 2 and quads[2].w == quads[3].w == 2):
                    continue
                rects = [[v.x + s.camera, v.y, v.w, v.h] for v in quads]
                if d.color == "#ff865c":
                    zone_draw.extend(rects)
                    live_parts.append(rects)
                else:
                    cues.append(rects[0])
            elif (
                d.color in ("#e7bd77", "#cbaeef", "#8bcfff", "#ff986b")
                and d.y in (spec.floorY - 2, spec.board.top - 2)
                and d.h == 3
                and i + 2 < len(draw)
            ):
                quads = draw[i : i + 3]
                if not all(
                    v.kind == "rect" and v.color == d.color and v.w == 2
                    for v in quads[1:]
                ):
                    continue
                rects = [[v.x + s.camera, v.y, v.w, v.h] for v in quads]
                if d.opacity == 1:
                    zone_draw.extend(rects)
                    live_parts.append(rects)
                else:
                    cues.append(rects[0])
        if truth:
            active += 1
            if t in {start for start, end in windows}:
                for left, top, right, bottom in truth:
                    z = engine.L.table(
                        lo=left, hi=right, y=bottom - 5, h=bottom - 5 - top
                    )
                    mid = (left + right) / 2
                    for px, py, expected in [
                        (left - 0.01, top, False),
                        (left, top, True),
                        (left + 0.01, top, True),
                        (right - 0.01, top, True),
                        (right, top, True),
                        (right + 0.01, top, False),
                        (mid, top - 0.01, False),
                        (mid, top, True),
                        (mid, bottom, True),
                        (mid, bottom + 0.01, False),
                    ]:
                        result = moves.inside(engine.L.table(x=px, y=py, hp=1), z)
                        assert result == expected, (t, px, py, result)
                        probes.append([t, px, py, result])

        real = raster([[l, u, r - l, b - u] for l, u, r, b in truth])
        visual = enclosed_region(raster(zone_draw))
        miss = int((real & ~visual).sum())
        extra = int((visual & ~real).sum())
        missmax = max(missmax, miss)
        extramax = max(extramax, extra)
        part_errors = []

        def position(rects):
            return (min(r[0] for r in rects), min(r[1] for r in rects))

        if key != "WT01":
            assert len(live_parts) == len(truth), (case, t, live_parts, truth)
            for (left, top, right, bottom), parts in zip(
                sorted(truth), sorted(live_parts, key=position)
            ):
                target = raster([[left, top, right - left, bottom - top]])
                part = enclosed_region(raster(parts))
                part_errors.append(
                    [int((target & ~part).sum()), int((part & ~target).sum())]
                )
        if miss or extra or any(a or b for a, b in part_errors):
            bad.append(t)
        now = {tuple(v) for v in cues}
        for v in now - last:
            starts.setdefault(str(v), []).append(t)
        last = now
        row = [t, truth, zone_draw, cues, miss, extra]
        if key != "WT01":
            row.append(part_errors)
        timeline.append(row)
        img = np.zeros((218, 960, 3), dtype="uint8")
        img[real[270:488]] = [215, 80, 56]
        img[visual[270:488]] = [77, 135, 235]
        img[(real & visual)[270:488]] = [107, 224, 158]
        atlas.paste(
            Image.fromarray(img).resize((150, 27), Image.Resampling.NEAREST),
            (t % 8 * 150, t // 8 * 27),
        )
    assert (
        active == sum(end - start for start, end in windows)
        and len(timeline) == duration
    )
    atlas.save(out / (case + ".png"))
    (out / (case + ".json.gz")).write_bytes(
        gzip.compress(json.dumps(timeline, separators=(",", ":")).encode(), mtime=0)
    )
    return dict(
        frames=duration,
        activeFrames=active,
        failedTicks=bad,
        maxMissing=missmax,
        maxExtra=extramax,
        warningStarts=starts,
        contactProbes=probes,
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--key", default="WT01", choices=["WT01", "WT08", "WT13", "WT15"])
    args = p.parse_args()
    if args.packed:
        ctx, vm = packed_runtime(args.packed, args.packed.parent, args.packed.stem)
        engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    check_enclosure_controls()
    events, moves = engine.L.execute(
        Path(__file__).with_name("probe_gate_steps.lua").read_text(encoding="utf-8-sig")
    )(engine.C, args.key)
    args.out.mkdir(parents=True, exist_ok=True)
    rows = {
        case: measure(x, args.out, case, events, moves, args.key)
        for case, x in [(args.key + "-L", 200), (args.key + "-R", 760)]
    }
    (args.out / "summary.json").write_text(json.dumps({"cases": rows}, indent=2) + "\n")
    print(
        [
            (k, len(v["failedTicks"]), v["maxMissing"], v["maxExtra"])
            for k, v in rows.items()
        ]
    )
