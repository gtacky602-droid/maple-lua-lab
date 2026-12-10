"""Extract green safety hints and colored danger zones independently on every frame of WZ12."""

from argparse import ArgumentParser
from pathlib import Path
import json
from audit_boss_reaction_routes import C, LEVELS, step


def record(out, packed=None):
    global C
    if packed:
        from audit_capitano_close_timing import packed_runtime
        import audit_boss_reaction_routes as engine

        ctx, vm = packed_runtime(packed, packed.parent, packed.stem)
        C = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
        from PIL import Image, ImageDraw
        from measure_canopy_native_cleanup import to_image

        panel = Image.new("RGB", (960, 3 * 170), "#232735")
        labels = ImageDraw.Draw(panel)
    s = C.new(12)
    C.action(s, "story_start")
    C.grantExp(s, LEVELS[31]["maple_reference_total_exp_to_reach"], "quest")
    C.enterStoryNode(s, "liyue-harbor")
    C.enterStoryNode(s, "azhdaha-dragon-seal-arena")
    w, spec = C.currentWeeklyBoss(s)
    w.form = 3
    w.pair[1], w.pair[2] = "pyro", "electro"
    w.rest = 0
    w.index = list(spec.orders[3].values()).index("WZ12") + 1
    a = s.actors[1]
    s.actors[2].hp = 0
    a.x, a.y, a.ground, a.inv = 278, 480, True, 0
    step(s)
    c = w.cast
    assert c.id == "WZ12" and c.element == "electro"
    samples = []
    last = None
    for tick in range(c.move.recovery):
        frame = C.frame(s, "rect", "standard")
        safety = []
        warning = []
        active = []
        for d in frame.draws.values():
            if d.kind == "rect":
                if d.color == "#7bdabe" and d.w == 96 and d.h == 3:
                    safety.append(round(d.x + s.camera + 48))
                if d.color in ("#fff0b6", "#ff885e") and d.h == 235:
                    (warning if d.color == "#fff0b6" else active).append(
                        [round(d.x + s.camera), round(d.w)]
                    )
        text = [
            d.text
            for d in frame.draws.values()
            if d.kind == "text" and d.color == "#bcf8dc"
        ]
        assert len(text) == len(safety)
        status = dict(
            safeLaneCenters=safety,
            safeLabel=text,
            dangerWarning=warning,
            dangerActive=active,
        )
        if status != last:
            samples.append(dict(first=tick, last=tick, **status))
            last = status
        else:
            samples[-1]["last"] = tick
        if packed and tick in (60, 120, 180):
            i = (60, 120, 180).index(tick)
            full = C.frame(s, "sprite", "h64c32")
            shot = to_image(ctx.raster(full, 640, 360), 640)
            panel.paste(shot.crop((0, 342, 960, 496)).convert("RGB"), (0, i * 170 + 16))
            labels.text(
                (2, i * 170 + 1),
                f"{packed.stem}  WZ12 electro  t{tick}  green refuge / amber danger / orange active",
                fill="white",
            )
        step(s)
    out.write_text(
        json.dumps(samples, ensure_ascii=False, indent=1) + "\n", encoding="utf8"
    )
    if packed:
        panel.save(out.with_suffix(".png"))
    print(len(samples), c.move.recovery)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    a = p.parse_args()
    record(a.out, a.packed)
