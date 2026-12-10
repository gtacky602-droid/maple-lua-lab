"""Render WT01 locked targets, impacts and recovery from the packed compositor."""

from argparse import ArgumentParser
import json
from pathlib import Path
from PIL import Image, ImageDraw
import audit_boss_reaction_routes as engine
from audit_gate_king_steps import setup
from audit_capitano_close_timing import packed_runtime
from measure_canopy_native_cleanup import to_image

if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("gil", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    g = args.gil
    ctx, vm = packed_runtime(g, g.parent, g.stem)
    C = engine.C = ctx.C
    engine.L, engine.empty = vm, vm.table()
    moments = (11, 12, 30, 71, 72, 77, 78, 132, 140, 203, 204, 216)
    shot = Image.new("RGB", (960, 105 * ((len(moments) + 1) // 2)), "#181925")
    note = ImageDraw.Draw(shot)
    s, w, spec, a = setup(480)
    c = w.cast
    worst = (0, 0)
    visible_dots = {}
    for t in range(c.move.total):
        f = C.frame(s, "sprite", "h64c32")
        rs, width = ctx.fitForeground(f, 5504)
        assert width == 640 and len(rs) <= 5504
        worst = max(worst, (len(rs), t))
        if t in moments:
            pos = moments.index(t)
            x = (pos % 2) * 480
            y = (pos // 2) * 105
            full = to_image(ctx.raster(f, 640, 360), 640)
            if t in (12, 72, 140):
                dots = [
                    d
                    for d in f.draws.values()
                    if d.kind == "rect" and d.color == "#fff3aa"
                ]
                counts = []
                for dot in dots:
                    x0, y0 = round(dot.x), round(dot.y)
                    pixel_counts = full.crop(
                        (x0 - 1, y0 - 1, x0 + 8, y0 + 7)
                    ).getcolors()
                    counts.append(
                        dict((color, count) for count, color in pixel_counts).get(
                            (255, 243, 170, 255), 0
                        )
                    )
                visible_dots[t] = counts
            im = full.crop((0, 335, 960, 515)).resize((480, 90))
            shot.paste(im.convert("RGB"), (x, y + 14))
            note.text((x + 3, y), f"{g.stem} / WT01 / tick {t}")
        engine.step(s)
    shot.save(args.out.with_suffix(".png"))
    args.out.write_text(
        json.dumps(
            dict(
                frames=300,
                width=640,
                maxRectangles=worst[0],
                worstTick=worst[1],
                visibleDotPixels=visible_dots,
            ),
            indent=2,
        )
        + "\n"
    )
