"""Render the readback foreground at reveal, last warning and detonation."""

from argparse import ArgumentParser
import json
from pathlib import Path
from PIL import Image, ImageDraw
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from audit_raiden_eye_inputs import setup
from measure_canopy_native_cleanup import to_image

if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("gil", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--budget", type=Path)
    args = p.parse_args()
    g = args.gil
    ctx, vm = packed_runtime(g, g.parent, g.stem)
    engine.C, engine.L, engine.empty = ctx.C, vm, vm.table()
    moments = (60, 359, 360, 371, 372)
    shot = Image.new("RGB", (960, 134 * len(moments)), "#171a28")
    title = ImageDraw.Draw(shot)
    load = {}
    for i, key in enumerate(("WR05", "WR05.triple")):
        s, w, spec, a = setup(key, 480)
        c = w.cast
        worst = 0
        frames = 0
        while w.cast and c.t < c.move.total:
            if args.budget:
                frame = engine.C.frame(s, "sprite", "h64c32")
                runs, width = ctx.fitForeground(frame, 5504)
                assert width == 640 and len(runs) <= 5504, (key, c.t, width, len(runs))
                worst = max(worst, len(runs))
                frames += 1
            if c.t in moments:
                t = c.t
                r = moments.index(t)
                frame = engine.C.frame(s, "sprite", "h64c32")
                im = (
                    to_image(ctx.raster(frame, 640, 360), 640)
                    .crop((0, 266, 960, 504))
                    .resize((480, 119))
                )
                shot.paste(im.convert("RGB"), (i * 480, r * 134 + 14))
                title.text((i * 480 + 3, r * 134), f"{g.stem}  {key}  tick {t}")
            engine.step(s)
        load[key] = {"frames": frames, "maxRectangles": worst}
    if args.budget:
        args.budget.write_text(json.dumps(load, indent=2) + "\n")
    shot.save(args.out)
