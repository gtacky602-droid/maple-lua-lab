"""Capture the packed foreground raster before and during each arm impact."""

from argparse import ArgumentParser
from pathlib import Path
from PIL import Image, ImageDraw
import audit_boss_reaction_routes as engine
from audit_raiden_arm_inputs import KEYS, setup
from audit_capitano_close_timing import packed_runtime
from measure_canopy_native_cleanup import to_image

if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("packed", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    gil = args.packed
    ctx, vm = packed_runtime(gil, gil.parent, gil.stem)
    core = engine.C = ctx.C
    engine.L, engine.empty = vm, vm.table()
    panel = Image.new("RGB", (960, 8 * 130), "#151728")
    ink = ImageDraw.Draw(panel)
    row = 0
    for key in KEYS:
        s, w, spec, a = setup(core, key, 595)
        c = w.cast
        at = {w[1] for w in c.move.windows.values()}
        while c.t < max(at) + 1:
            t = c.t
            if t + 1 in at or t in at:
                col = 480 if t in at else 0
                f = core.frame(s, "sprite", "h64c32")
                shot = (
                    to_image(ctx.raster(f, 640, 360), 640)
                    .crop((0, 265, 960, 495))
                    .resize((480, 115))
                )
                panel.paste(shot.convert("RGB"), (col, row * 130 + 14))
                ink.text(
                    (col + 4, row * 130),
                    f"{gil.stem}  {key}  tick {t}  "
                    + ("hit active" if col else "warning"),
                )
                if col:
                    row += 1
            engine.step(s)
    assert row == 8
    panel.save(args.out)
