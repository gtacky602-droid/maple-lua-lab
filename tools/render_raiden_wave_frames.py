"""Read WR12's final compositor and verify the closest jump boundary in the GIL."""

from argparse import ArgumentParser
import json
from pathlib import Path
from PIL import Image, ImageDraw
import audit_boss_reaction_routes as engine
from audit_raiden_arm_inputs import setup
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
    moments = (60, 84, 119, 120, 132, 150, 210, 300, 330, 390, 410, 445)
    shot = Image.new("RGB", (960, 105 * ((len(moments) + 1) // 2)), "#181925")
    note = ImageDraw.Draw(shot)
    s, w, spec, a = setup(C, "WR12", 240)
    c = w.cast
    origin = a.hp
    worst = (0, 0)
    reveals = {}
    for t in range(c.move.total):
        f = C.frame(s, "sprite", "h64c32")
        rs, width = ctx.fitForeground(f, 5504)
        assert width == 640 and len(rs) <= 5504
        worst = max(worst, (len(rs), t))
        if t in moments:
            pos = moments.index(t)
            x = (pos % 2) * 480
            y = (pos // 2) * 105
            im = (
                to_image(ctx.raster(f, 640, 360), 640)
                .crop((0, 335, 960, 515))
                .resize((480, 90))
            )
            shot.paste(im.convert("RGB"), (x, y + 14))
            note.text((x + 3, y), f"{g.stem} / WR12 / tick {t}")
        engine.step(s)
    shot.save(args.out.with_suffix(".png"))
    threshold = {}
    for t0 in (113, 114, 115, 116):
        s, w, spec, a = setup(C, "WR12", 240)
        c = w.cast
        hp = a.hp
        while c.t < 120:
            if c.t == t0:
                C.action(s, "jump")
            engine.step(s, jump=c.t >= t0)
        threshold[t0] = {"atImpactY": round(a.y, 3), "damage": hp - a.hp}
    assert [r["damage"] for r in threshold.values()] == [0, 0, 12, 12], threshold
    args.out.write_text(
        json.dumps(
            {
                "frames": 600,
                "maxRectangles": worst[0],
                "worstTick": worst[1],
                "minimumWidth": 640,
                "closestJump": threshold,
            },
            indent=2,
        )
        + "\n"
    )
