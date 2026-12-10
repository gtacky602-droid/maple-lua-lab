"""Measure selected indexed profiles through the renderer embedded in R454, offline."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from skimage.color import deltaE_ciede2000, rgb2lab

from audit_boss_raster import profiles, runs
from audit_chapter_h48_budget import ASSETS, FILES, PROFILE, protected, pixels, encode
from measure_canopy_native_cleanup import startup, to_image
from rect_decompose import optimize


def delta(a, b):
    a, b = np.asarray(a), np.asarray(b)
    ma, mb = a[:, :, 3] > 0, b[:, :, 3] > 0
    both = ma & mb
    union = ma | mb
    different = np.any(a != b, axis=2) & union
    ya, xa = np.nonzero(union)
    if not len(ya):
        raise ValueError("Empty boss raster")
    box = np.s_[ya.min() : ya.max() + 1, xa.min() : xa.max() + 1]
    values = deltaE_ciede2000(
        rgb2lab(a[box][:, :, :3])[both[box]], rgb2lab(b[box][:, :, :3])[both[box]]
    )
    return dict(
        changedPixels=int(different.sum()),
        unionPixels=int(union.sum()),
        changedFraction=round(float(different.sum() / union.sum()), 6),
        iou=round(float(both.sum() / union.sum()), 6),
        groundPx=int(abs(np.nonzero(ma)[0].max() - np.nonzero(mb)[0].max())),
        median=round(float(np.median(values)), 4),
        p95=round(float(np.percentile(values, 95)), 4),
        p99=round(float(np.percentile(values, 99)), 4),
        maxDeltaE=round(float(np.max(values)), 4),
    )


def native_grid(grid, lua):
    return lua.table_from(
        {"width": grid["width"], "height": grid["height"], "runs": runs(grid)},
        recursive=True,
    )


def isolated(ctx, lua, art, g, boss, scale, flip, res):
    art.profiles[PROFILE] = g
    f = lua.eval("{draws={}}")
    w, h = (159, 149) if boss == "canopy" else (69, 86)
    ctx.C.drawFieldDisplayArt(
        f,
        art,
        475.35,
        354.25,
        h * scale,
        "rect",
        PROFILE,
        flip,
        None,
        None,
        None,
        w * scale,
    )
    rr = ctx.raster(f, res, res * 9 // 16)
    # Leave the platform emitted by MapleView outside the crop.
    image = to_image(rr, res).crop((320, 110, 630, 385))
    return image


def board(rows, output, candidate_label="indexed candidate"):
    width, height = 240, 178
    canvas = Image.new("RGB", (width * 3, (height + 21) * len(rows)), "#2d303a")
    draw = ImageDraw.Draw(canvas)
    for i, (key, a, b) in enumerate(rows):
        top = i * (height + 21)
        draw.text(
            (6, top + 3),
            key + "   shipped | " + candidate_label + " | display delta",
            fill="white",
        )
        aa, bb = np.array(a), np.array(b)
        mask = np.any(aa != bb, axis=2)
        diff = np.zeros_like(aa)
        diff[mask] = [255, 128, 82, 255]
        common = Image.fromarray(np.maximum(aa[:, :, 3], bb[:, :, 3])).getbbox()
        for j, p in enumerate([a, b, Image.fromarray(diff)]):
            p = p.crop(common)
            p.thumbnail((width, height), Image.Resampling.NEAREST)
            canvas.paste(
                p,
                (
                    j * width + (width - p.width) // 2,
                    top + 19 + (height - p.height) // 2,
                ),
                p,
            )
    canvas.save(output)


def run(gil, output, only=None):
    ctx, lua, s = startup(gil)
    metrics = {}
    refs = {}
    scene = []
    for boss, (_, filename) in FILES.items():
        if only and only != boss:
            continue
        before = json.loads((ASSETS / filename).read_text(encoding="utf8"))
        after = json.loads((output / (boss + "-h48.json")).read_text(encoding="utf8"))
        root = ctx.C[boss + "SheetArt"]
        panels = []
        outline = {}
        for key, base in before["poses"].items():
            art = root[key]
            old = art.profiles[PROFILE]
            baseline = profiles(base)[PROFILE]
            new = native_grid(profiles(after["poses"][key])[PROFILE], lua)
            protected_plane = protected(boss, key, pixels(base)[:, :, 3] > 0).astype(
                "uint8"
            )
            locked_grid = native_grid(
                encode(protected_plane, np.array([[255, 0, 255]], dtype="uint8")), lua
            )
            assert len(old.runs) == len(runs(baseline)), (boss, key)
            refs[(boss, key)] = (art, old, new)
            exact = optimize(
                dict(
                    width=baseline["width"],
                    height=baseline["height"],
                    runs=runs(baseline),
                )
            )[0]
            compressed = native_grid(exact, lua)
            candidate_profile = profiles(after["poses"][key])[PROFILE]
            repacked = optimize(
                dict(
                    width=candidate_profile["width"],
                    height=candidate_profile["height"],
                    runs=runs(candidate_profile),
                )
            )[0]
            packed_candidate = native_grid(repacked, lua)
            samples = []
            for scale in [1.0, 1.5] if boss == "canopy" else [1.0, 1.4]:
                for res in [624, 640]:
                    for flip in [False, True]:
                        a = isolated(ctx, lua, art, old, boss, scale, flip, res)
                        b = isolated(ctx, lua, art, new, boss, scale, flip, res)
                        e = isolated(ctx, lua, art, compressed, boss, scale, flip, res)
                        combined = isolated(
                            ctx, lua, art, packed_candidate, boss, scale, flip, res
                        )
                        projected = (
                            np.array(
                                isolated(
                                    ctx, lua, art, locked_grid, boss, scale, flip, res
                                )
                            )[:, :, 3]
                            > 0
                        )
                        protected_count = int(projected.sum())
                        protected_diff = int(
                            (
                                np.any(np.array(a) != np.array(b), axis=2) & projected
                            ).sum()
                        )
                        samples.append(
                            dict(
                                scale=scale,
                                width=res,
                                flip=flip,
                                projectedLockedPixels=protected_count,
                                changedAtProjectedLock=protected_diff,
                                overpaintChangedAtProjectedLock=int((
                                    np.any(np.array(a) != np.array(combined), axis=2) & projected
                                ).sum()),
                                indexed=delta(a, b),
                                exactOverpaint=delta(a, e),
                                candidateOverpaint=delta(a, combined),
                            )
                        )
                        if scale == 1 and res == 640 and not flip:
                            panels.append((key, a, b))
            outline[key] = dict(
                candidateOverpaintRectangles=len(repacked["runs"]),
                exactArtRectangles=len(exact["runs"]),
                shippedRectangles=len(old.runs),
                indexedRectangles=len(new.runs),
                samples=samples,
            )
            art.profiles[PROFILE] = old
        board(panels, output / (boss + "-r454-zoom.png"))
        metrics[boss] = outline
    for case in ["Canopy", "LanternShell", "LanternFinal"]:
        if only and ((case == "Canopy") != (only == "canopy")):
            continue
        if s.rectAuditCase != case:
            for key in ["KeyboardDropKey", "KeyboardInteractKey"]:
                events = lua.globals().events
                events[key + "Down"]()
                events[key + "Up"]()
                if ctx.state()[0].rectAuditCase == case:
                    break
        s = ctx.state()[0]
        assert s.rectAuditCase == case
        for _ in range(5):
            ctx.update(0.12)
        images = []
        v = []
        for variant in [1, 2]:
            for art, old, new in refs.values():
                art.profiles[PROFILE] = old if variant == 1 else new
            f = ctx.C.frame(s, "sprite", "h64c32")
            ctx.fitForeground(f, 5503)
            fit, width = ctx.fitForeground(f, 5504)
            fixed = ctx.raster(f, 640, 360)
            images.append(to_image(fixed, 640))
            v.append(
                dict(
                    pose=s.rectAuditBody.pose,
                    rawBody=s.rectAuditBody.count,
                    width=width,
                    foreground=len(fit),
                    at640=len(fixed),
                )
            )
        scene.append(
            dict(case=case, shipped=v[0], candidate=v[1], fullFrame640=delta(*images))
        )
    (output / "r454-zoom.json").write_text(
        json.dumps(
            dict(
                stage=gil.name,
                sha256=sha256(gil.read_bytes()).hexdigest(),
                isolated=metrics,
                scenes=scene,
            ),
            indent=2,
        )
        + "\n",
        encoding="utf8",
    )
    print(scene)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("gil", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--only", choices=tuple(FILES))
    args = p.parse_args()
    run(args.gil.resolve(), args.output, args.only)
