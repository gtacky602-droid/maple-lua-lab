"""Track the visible detonation and hitbox independently for every surviving eye."""

from argparse import ArgumentParser
import gzip
import json
from pathlib import Path
import numpy as np
from PIL import Image
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from audit_raiden_arm_geometry import (
    ROOT,
    raster,
    enclosed_region,
    check_enclosure_controls,
)
from audit_raiden_eye_inputs import setup


def inject(src, packed):
    if packed:
        src = (
            src.split('modules["weekly-raiden"]=function()')[1]
            .split('modules["weekly-shouki"]=function()')[0]
            .strip()[:-3]
        )

    def once(a, b):
        nonlocal src
        assert src.count(a) == 1, a
        src = src.replace(a, b)

    sig = "local function " + ("aF" if packed else "area") + "(s,w,spec,c,i,b)"
    once(sig, sig + "\n probeHit[#probeHit+1]={i,b.lo,b.y-b.h,b.hi,b.y+6}")
    obj = "G" if packed else "obj"
    marker = (
        "b.targets[#b.targets+1]={kind='eye',x="
        + obj
        + ".x,charges="
        + obj
        + ".charges}"
    )
    once(marker, marker + "\n local probeFirst=#f.draws")
    final = (
        "elseif G.hp>0 and G.kind=='shade'then"
        if packed
        else "elseif obj.hp>0 and obj.kind=='shade' then"
    )
    once(
        final,
        """do local rects={};for j=probeFirst+1,#f.draws do local r=f.draws[j];if r.kind=='rect' then rects[#rects+1]={r.x+s.camera,r.y,r.w,r.h};if r.color=="#f4d6ff" or (r.color=="#bd9afa" and r.w==176 and r.h==3) then probeActive[OBJ.index]=true end end end
       probeDraw[OBJ.index]=rects end
""".replace("OBJ", obj)
        + final,
    )
    return src


def measure(key, x, controller, vm, out):
    core = engine.C
    s, w, spec, a = setup(key, x)
    c = w.cast
    records = []
    atlas = Image.new("P", (240 * 8, 52 * ((c.move.total + 7) // 8)))
    palette = [13, 16, 28, 156, 138, 191, 82, 155, 251, 112, 226, 153, 240, 94, 48] + [
        0
    ] * 753
    atlas.putpalette(palette)
    maxmiss = maxextra = 0
    bad = 0
    active = []
    temporal_mismatches = []
    im = Image.new("RGB", (960, 540), "#181d27")
    for t in range(c.move.total):
        vm.globals().probeHit = vm.table()
        vm.globals().probeDraw = vm.table()
        vm.globals().probeActive = vm.table()
        if t:
            s.t += 1 / 60
            controller.finish(s, w, spec, 1 / 60)
        f = vm.table(draws=vm.table(), weeklyBoss=vm.table())
        controller.observe(f, s, w, spec, "rect", "standard")
        refs = [list(v.values()) for v in vm.globals().probeHit.values()]
        rects = {
            int(i): [list(r.values()) for r in entry.values()]
            for i, entry in vm.globals().probeDraw.items()
        }
        pixels = np.zeros((208, 960), dtype="uint8")
        for retained in rects.values():
            pixels[raster(retained)[284:492]] = 1
        active_ids = sorted(vm.globals().probeActive.keys())
        failed = {v[0] for v in refs} != set(active_ids)
        if failed:
            temporal_mismatches.append(t)
        if refs:
            for idx, l, top, r, bot in refs:
                expected = raster([[l, top, r - l, bot - top]])
                ink = raster(rects[idx])
                # Flood only the local bounding area (this eye never shares
                # an attack region with another eye).
                xs = np.where(expected | ink)[1]
                ys = np.where(expected | ink)[0]
                lx, rx = int(xs.min()), int(xs.max() + 1)
                ty, by = int(ys.min()), int(ys.max() + 1)
                visible = enclosed_region(ink[ty:by, lx:rx])
                truth = expected[ty:by, lx:rx]
                miss = int((truth & ~visible).sum())
                extra = int((visible & ~truth).sum())
                maxmiss = max(maxmiss, miss)
                maxextra = max(maxextra, extra)
                failed |= bool(miss or extra)
                subpixels = pixels[ty - 284 : by - 284, lx:rx]
                subpixels[truth] = 2
                subpixels[visible] = 4
                subpixels[truth & visible] = 3
                if t == 360:
                    local = np.zeros((by - ty, rx - lx, 3), dtype="uint8")
                    local[truth] = [80, 150, 255]
                    local[visible] = [240, 94, 48]
                    local[visible & truth] = [112, 226, 153]
                    im.paste(Image.fromarray(local), (lx, ty))
            active.append(t)
        tile = Image.fromarray(pixels).convert("P")
        tile.putpalette(palette)
        atlas.paste(
            tile.resize((240, 52), Image.Resampling.NEAREST), (t % 8 * 240, t // 8 * 52)
        )
        bad += failed
        records.append([t, refs, rects, active_ids])
    case = key + ("-L" if x < 480 else "-R")
    atlas.save(out / (case + "-frames.png"), optimize=True)
    path = out / (case + ".json.gz")
    path.write_bytes(
        gzip.compress(json.dumps(records, separators=(",", ":")).encode(), mtime=0)
    )
    im.crop((0, 285, 960, 490)).save(out / (case + ".png"))
    return dict(
        frames=len(records),
        active=active,
        failedTicks=bad,
        phaseMismatchTicks=temporal_mismatches,
        maxMissingPx=maxmiss,
        maxExtraPx=maxextra,
    )


if __name__ == "__main__":
    check_enclosure_controls()
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--source", type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        core = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
        file = (
            a.source
            or a.packed.parent
            / "work"
            / a.packed.stem
            / "work/readback/MapleLogic010.lua"
        )
    else:
        vm, core = engine.L, engine.C
        file = a.source or ROOT / "weekly-raiden.lua"
    controller = vm.execute(inject(file.read_text(encoding="utf8"), bool(a.packed)))(
        vm.eval("function(c)return setmetatable({},{__index=c})end")(core)
    )
    results = {}
    for k in ("WR05", "WR05.triple"):
        for x in (160, 805):
            results[k + ("-L" if x < 480 else "-R")] = measure(
                k, x, controller, vm, a.out
            )
    (a.out / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    print(results)
