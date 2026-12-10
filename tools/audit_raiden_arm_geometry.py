"""Record real Raiden area calls and the corresponding emitted attack rectangles."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
import audit_boss_reaction_routes as engine
from audit_raiden_arm_inputs import KEYS, setup
from audit_capitano_close_timing import packed_runtime

ROOT = Path(__file__).resolve().parents[1]


def hook(source, packed):
    def once(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)

    if packed:
        prefix = 'modules["weekly-raiden"]=function()'
        source = (
            source.split(prefix)[1]
            .split('modules["weekly-shouki"]=function()')[0]
            .strip()
        )
        assert source.endswith("end")
        source = source[:-3].strip()
    sig = "local function " + ("aF" if packed else "area") + "(s,w,spec,c,i,b)"
    once(sig, sig + "\n table.insert(probeHit,{i,b.lo,b.y-b.h,b.hi,b.y+6})")
    loop = (
        "for _,W in ipairs(ac(spec,c))do"
        if packed
        else "for _,hint in ipairs(warnings(spec,c)) do"
    )
    # This loop also appears in aiAvoidTarget; the draw loop starts at b.warnings={}.
    anchor = "b.warnings={}\n" + ("" if packed else "  ") + loop
    once(anchor, anchor + "\n local probeStart=#f.draws")
    slot = "b.warnings[#b.warnings+1]="
    var = "W" if packed else "hint"
    once(
        slot,
        """do local list={};for j=probeStart+1,#f.draws do list[#list+1]=f.draws[j] end
     probeDraw[#probeDraw+1]={at=VAR.at,draws=list} end
""".replace("VAR", var)
        + slot,
    )
    return source


def raster(rects):
    mask = np.zeros((540, 960), dtype=bool)
    for x, y, w, h in rects:
        l, r = max(0, math.ceil(x - 0.5)), min(960, math.ceil(x + w - 0.5))
        u, b = max(0, math.ceil(y - 0.5)), min(540, math.ceil(y + h - 0.5))
        if r > l and b > u:
            mask[u:b, l:r] = True
    return mask


def enclosed_region(ink):
    """Include enclosed clear pixels, preserving all space connected to the exterior."""
    if not ink.any():
        return ink.copy()
    ys, xs = np.where(ink)
    x1, x2 = xs.min(), xs.max() + 1
    y1, y2 = ys.min(), ys.max() + 1
    # fromarray shares a read-only buffer; PIL's floodfill catches and omits a
    # failed assignment there. Make it writable and verify the outside seed.
    crop = Image.fromarray(np.pad(ink[y1:y2, x1:x2].astype("uint8") * 255, 1)).copy()
    ImageDraw.floodfill(crop, (0, 0), 128)
    assert crop.getpixel((0, 0)) == 128
    region = ink.copy()
    region[y1:y2, x1:x2] = np.asarray(crop)[1:-1, 1:-1] != 128
    return region


def check_enclosure_controls():
    ink = np.zeros((12, 17), dtype=bool)
    ink[2:10, 3] = ink[2:10, 13] = True
    ink[2, 3:14] = ink[9, 3:14] = True
    assert enclosed_region(ink).sum() == 8 * 11
    ink[2, 7] = False
    assert np.array_equal(enclosed_region(ink), ink)
    ink[:] = False
    ink[2, 4] = ink[8, 11] = True
    assert np.array_equal(enclosed_region(ink), ink)
    assert not enclosed_region(np.zeros_like(ink)).any()


def run(src, vm, core, out, packed):
    check_enclosure_controls()
    apply = vm.execute(hook(src, packed))
    # A private context keeps probe controller closures out of live game dispatcher.
    private = vm.eval("function(C)return setmetatable({},{__index=C}) end")(core)
    controller = apply(private)
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    representative = []
    for key in KEYS:
        for start in (365, 595):
            s, w, spec, a = setup(core, key, start)
            c = w.cast
            ticks = []
            frames = []
            max_under = max_over = 0
            bad_frames = 0
            for tick in range(c.move.total):
                vm.globals().probeHit = vm.table()
                vm.globals().probeDraw = vm.table()
                if tick:
                    s.t += 1 / 60
                    controller.finish(s, w, spec, 1 / 60)
                if w.cast and w.cast.key != key:
                    raise AssertionError(key)
                f = vm.table(draws=vm.table(), weeklyBoss=vm.table())
                controller.observe(f, s, w, spec, "rect", "standard")
                refs = [list(row.values()) for row in vm.globals().probeHit.values()]
                groups = []
                for g in vm.globals().probeDraw.values():
                    rects = [
                        [r.x + s.camera, r.y, r.w, r.h]
                        for r in g.draws.values()
                        if r.kind == "rect"
                    ]
                    groups.append([g.at, rects])
                active_rects = [
                    rect for at, rects in groups if at <= tick for rect in rects
                ]
                hit_rects = [[l, u, r - l, b - u] for _, l, u, r, b in refs]
                ref = raster(hit_rects)
                vis = raster(active_rects)
                vis = enclosed_region(vis)
                under = int((ref & ~vis).sum())
                over = int((vis & ~ref).sum())
                bad_frames += bool(under or over)
                max_under = max(max_under, under)
                max_over = max(max_over, over)
                ticks.append([tick, refs, groups, under, over])
                # Lossless three-colour mask. Each image covers one sampled game tick.
                indexed = Image.fromarray(
                    (vis.astype("uint8") + ref.astype("uint8") * 2)
                )
                indexed.putpalette(
                    [10, 13, 23, 239, 93, 47, 83, 157, 255, 111, 228, 152] + [0] * 756
                )
                frames.append(indexed.crop((0, 300, 960, 500)))
                if refs and tick == c.move.windows[1][1]:
                    representative.append((key, start, frames[-1].copy()))
            name = key + ("-left" if start < 480 else "-right")
            # Sprite sheet includes repeated ticks (GIF encoders can coalesce identical frames).
            atlas = Image.new("P", (240 * 8, 50 * ((len(frames) + 7) // 8)))
            atlas.putpalette(frames[0].getpalette())
            for i, frame in enumerate(frames):
                atlas.paste(
                    frame.resize((240, 50), Image.Resampling.NEAREST),
                    (i % 8 * 240, i // 8 * 50),
                )
            atlas.save(out / (name + ".png"), optimize=True)
            data = json.dumps(ticks, separators=(",", ":")).encode()
            import gzip

            (out / (name + ".json.gz")).write_bytes(gzip.compress(data, mtime=0))
            report[name] = dict(
                frames=len(ticks),
                activeFrames=sum(bool(t[1]) for t in ticks),
                failedFrames=bad_frames,
                maxMissingPx=max_under,
                maxExtraPx=max_over,
                starts=[list(v.values()) for v in c.move.windows.values()],
                firstVisible=[
                    next(
                        (
                            row[0]
                            for row in ticks
                            if any(g[0] == win[1] and g[1] for g in row[2])
                        ),
                        None,
                    )
                    for win in c.move.windows.values()
                ],
                traceSHA256=hashlib.sha256(data).hexdigest(),
            )
    gallery = Image.new("RGB", (480, 120 * len(representative)), (10, 13, 23))
    d = ImageDraw.Draw(gallery)
    for i, (k, x, im) in enumerate(representative):
        gallery.paste(im.convert("RGB").resize((480, 100)), (0, i * 120 + 20))
        d.text(
            (4, i * 120), f"{k} / x{x} / green=both blue=hit only orange=effect only"
        )
    gallery.save(out / "overlay.png")
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        {
            k: (v["frames"], v["failedFrames"], v["maxMissingPx"], v["maxExtraPx"])
            for k, v in report.items()
        }
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--source", type=Path)
    a = p.parse_args()
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        core = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
        src = (
            a.source
            or a.packed.parent
            / "work"
            / a.packed.stem
            / "work/readback/MapleLogic010.lua"
        ).read_text(encoding="utf8")
    else:
        vm, core = engine.L, engine.C
        src = (a.source or ROOT / "weekly-raiden.lua").read_text(encoding="utf8")
    run(src, vm, core, a.out, bool(a.packed))
