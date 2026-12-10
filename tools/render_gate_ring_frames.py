"""Render each ring cue and impact through the packed game's foreground budget."""

from argparse import ArgumentParser
from pathlib import Path
import json
from PIL import Image, ImageDraw
import audit_boss_reaction_routes as engine
from audit_gate_king_steps import setup
from audit_capitano_close_timing import packed_runtime
from measure_canopy_native_cleanup import to_image

if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("key")
    p.add_argument("gil", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    ctx, vm = packed_runtime(a.gil, a.gil.parent, a.gil.stem)
    engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    s, w, _, actor = setup(480, a.key)
    windows = [list(z.values()) for z in w.cast.move.windows.values()]
    cues = [max(w.cast.move.locks[1], i - 74) for i, j in windows]
    moments = sorted(
        {
            t
            for (start, end), cue in zip(windows, cues)
            for t in (cue - 1, cue, start - 1, start, end - 1, end)
        }
    )
    out = Image.new("RGB", (960, 135 * ((len(moments) + 1) // 2)), "#181925")
    text = ImageDraw.Draw(out)
    dims = []
    markers = {}
    maximum = 0
    for tick in range(moments[-1] + 1):
        if tick in moments:
            f = engine.C.frame(s, "sprite", "h64c32")
            runs, width = ctx.fitForeground(f, 5504)
            dims.append(width)
            maximum = max(maximum, len(runs))
            full = to_image(ctx.raster(f, width, width * 9 // 16), width)
            if tick in cues:
                counts = []
                for d in f.draws.values():
                    if (
                        d.kind == "rect"
                        and d.color == "#fff3aa"
                        and d.w == 6
                        and d.h == 5
                    ):
                        x, y = round(d.x), round(d.y)
                        counts.append(
                            next(
                                (
                                    count
                                    for count, color in full.crop(
                                        (x - 1, y - 1, x + 8, y + 7)
                                    ).getcolors()
                                    if color == (255, 243, 170, 255)
                                ),
                                0,
                            )
                        )
                markers[tick] = counts
            i = moments.index(tick)
            x = i % 2 * 480
            y = i // 2 * 135
            out.paste(
                full.crop((0, 260, 960, 500)).resize((480, 120)).convert("RGB"),
                (x, y + 13),
            )
            text.text((x + 3, y), f"{a.gil.stem} / {a.key} / tick {tick}")
        engine.step(s)
    a.out.parent.mkdir(exist_ok=True, parents=True)
    out.save(a.out.with_suffix(".png"))
    record = dict(
        ticks=moments, widths=dims, maxRectangles=maximum, visibleDotPixels=markers
    )
    a.out.write_text(json.dumps(record, indent=2) + "\n")
    print(a.key, record)
