"""Compare each WR12 wavefront's independent draw group and real area call at 60Hz."""

from argparse import ArgumentParser
from pathlib import Path
from collections import Counter
import gzip, json
import numpy as np
from PIL import Image
from audit_raiden_arm_geometry import (
    ROOT,
    raster,
    enclosed_region,
    check_enclosure_controls,
)
from audit_raiden_arm_inputs import setup
from audit_capitano_close_timing import packed_runtime
import audit_boss_reaction_routes as engine


def instrument(src, packed):
    if packed:
        src = (
            src.split('modules["weekly-raiden"]=function()')[1]
            .split('modules["weekly-shouki"]=function()')[0]
            .strip()[:-3]
        )

    def replace(old, new):
        nonlocal src
        assert src.count(old) == 1, old
        src = src.replace(old, new)

    sig = "local function " + ("aF" if packed else "area") + "(s,w,spec,c,i,b)"
    replace(sig, sig + "\n probeHits[probeKey]={b.lo,b.y-b.h,b.hi,b.y+6}")
    use = "else " + (
        "aF(s,w,spec,c,p.group,am" if packed else "area(s,w,spec,c,p.group,band"
    )
    identify = "p.group..':'..p.x..':'..p.dir"
    replace(use, "else probeKey=" + identify + ";" + use[5:])
    loop = "for _,p in ipairs(c.waves)" + ("do" if packed else " do")
    replace(loop, loop + "\n local first=#f.draws;local id=" + identify)
    marker = (
        "stroke(12,54-flicker,7,5,O)" if packed else "rect(p.drawX-5,y-51,10,15,pale)"
    )
    replace(
        marker,
        marker
        + "\n local rs={};for j=first+1,#f.draws do local r=f.draws[j];rs[#rs+1]={r.x+s.camera,r.y,r.w,r.h} end;probeDraw[id]=rs",
    )
    return src


def measure(vm, core, controller, x, out, case):
    s, w, spec, a = setup(core, "WR12", x)
    c = w.cast
    rows = []
    bad = []
    spawns = {}
    firing = {}
    maxmiss = maxextra = 0
    atlas = Image.new("P", (240 * 8, 23 * 75))
    palette = [11, 14, 24, 148, 138, 187, 84, 155, 250, 100, 226, 150, 240, 94, 47] + [
        0
    ] * 753
    atlas.putpalette(palette)
    for t in range(c.move.total):
        vm.globals().probeHits = vm.table()
        vm.globals().probeDraw = vm.table()
        if t:
            s.t += 1 / 60
            controller.finish(s, w, spec, 1 / 60)
        f = vm.table(draws=vm.table(), weeklyBoss=vm.table())
        controller.observe(f, s, w, spec, "rect", "standard")
        refs = {k: list(v.values()) for k, v in vm.globals().probeHits.items()}
        shapes = {
            k: [list(r.values()) for r in v.values()]
            for k, v in vm.globals().probeDraw.items()
        }
        bright = sorted(
            round(v.x + s.camera + 36)
            for v in f.draws.values()
            if v.kind == "rect" and v.w == 72 and v.h == 3 and v.color == "#f4e9ff"
        )
        for p in bright:
            if t == 0 or p not in rows[-1][3]:
                firing.setdefault(p, []).append(t)
        assert refs.keys() == shapes.keys(), (case, t, refs.keys(), shapes.keys())
        pixels = np.zeros((92, 960), dtype="uint8")
        miss = extra = 0
        for p in bright:
            pixels[71:73, max(0, p - 36) : min(960, p + 36)] = 1
        for key, (l, u, r, b) in refs.items():
            spawns.setdefault(key, t)
            truth = raster([[l, u, r - l, b - u]])[400:492]
            vis = raster(shapes[key])[400:492]
            vis = enclosed_region(vis)
            miss += int((truth & ~vis).sum())
            extra += int((vis & ~truth).sum())
            pixels[truth] = 2
            pixels[vis] = 4
            pixels[truth & vis] = 3
        if miss or extra:
            bad.append(t)
        maxmiss, maxextra = max(maxmiss, miss), max(maxextra, extra)
        rows.append([t, refs, shapes, bright, miss, extra])
        tile = Image.fromarray(pixels).convert("P")
        tile.putpalette(palette)
        atlas.paste(
            tile.resize((240, 23), Image.Resampling.NEAREST), (t % 8 * 240, t // 8 * 23)
        )
    counts = Counter(spawns.values())
    assert counts == {120: 2, 210: 2, 300: 2, 390: 6}, counts
    atlas.save(out / (case + ".png"), optimize=True)
    (out / (case + ".json.gz")).write_bytes(
        gzip.compress(json.dumps(rows, separators=(",", ":")).encode(), mtime=0)
    )
    return dict(
        frames=len(rows),
        activeFrames=sum(bool(r[1]) for r in rows),
        projectiles=spawns,
        postWarningStarts=firing,
        maxMissingPx=maxmiss,
        maxExtraPx=maxextra,
        failedTicks=bad,
    )


if __name__ == "__main__":
    check_enclosure_controls()
    p = ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--packed", type=Path)
    p.add_argument("--source", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.packed:
        ctx, vm = packed_runtime(a.packed, a.packed.parent, a.packed.stem)
        core = engine.C = ctx.C
        engine.L, engine.empty = vm, vm.table()
        source = (
            a.source
            or a.packed.parent
            / "work"
            / a.packed.stem
            / "work/readback/MapleLogic010.lua"
        )
    else:
        vm, core = engine.L, engine.C
        source = a.source or ROOT / "weekly-raiden.lua"
    ctrl = vm.execute(instrument(source.read_text(encoding="utf8"), bool(a.packed)))(
        vm.eval("function(c)return setmetatable({},{__index=c})end")(core)
    )
    cases = {
        case: measure(vm, core, ctrl, x, a.out, case)
        for x, case in [(160, "WR12-L"), (805, "WR12-R")]
    }
    (a.out / "summary.json").write_text(json.dumps({"cases": cases}, indent=2) + "\n")
    print(
        [
            (k, len(r["failedTicks"]), r["maxMissingPx"], r["maxExtraPx"])
            for k, r in cases.items()
        ]
    )
