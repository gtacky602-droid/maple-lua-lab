"""Locate firebox changes in the R454 composite at the eight audited transforms."""

import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from audit_chapter_h48_budget import ASSETS, FILES, PROFILE, encode, pixels, profiles
from audit_chapter_h48_zoom import isolated, native_grid, startup
from build_lantern_sheet_poses import FIREBOXES


def audit(gil, inputs, output):
    ctx, lua, _ = startup(gil)

    def read(path):
        return json.loads(path.read_text(encoding="utf8"))["poses"]

    assets = [
        read(ASSETS / FILES["lantern"][1]),
        read(inputs / "lantern-h48.json"),
        read(inputs / "lantern-halo2/lantern-h48.json"),
    ]
    metrics = {}
    sheet = Image.new("RGB", (860, 4 * 165), "#20232c")
    draw = ImageDraw.Draw(sheet)
    overview = Image.new("RGB", (600, 4 * 200), "#20232c")
    labels = ImageDraw.Draw(overview)
    for row, (pose, (x0, y0, x1, y1)) in enumerate(FIREBOXES.items()):
        art = ctx.C.lanternSheetArt[pose]
        grids = [art.profiles[PROFILE]] + [
            native_grid(profiles(v[pose])[PROFILE], lua) for v in assets[1:]
        ]
        rgba = pixels(assets[0][pose])
        h, w = rgba.shape[:2]
        plane = np.zeros((h, w), dtype=np.uint8)
        inside = np.s_[
            int(y0 * h) : int(np.ceil(y1 * h)), int(x0 * w) : int(np.ceil(x1 * w))
        ]
        plane[inside] = rgba[inside][:, :, 3] > 0
        marker = native_grid(
            encode(plane, np.array([[255, 0, 255]], dtype="uint8")), lua
        )
        cases = []
        best = (-1, -1, -1)
        for scale in [1.0, 1.4]:
            for width in [624, 640]:
                for flip in [False, True]:

                    def draw_grid(g):
                        return np.asarray(
                            isolated(ctx, lua, art, g, "lantern", scale, flip, width)
                        )

                    baseline, regular, halo = map(draw_grid, grids)
                    roi = draw_grid(marker)[:, :, 3] > 0
                    warm = (
                        (
                            baseline[:, :, 0].astype(int)
                            > baseline[:, :, 1].astype(int) + 16
                        )
                        & (
                            baseline[:, :, 1].astype(int)
                            > baseline[:, :, 2].astype(int) + 12
                        )
                        & roi
                    )
                    full_diffs = [
                        np.any(baseline != p, axis=2) for p in (regular, halo)
                    ]
                    diffs = [d & roi for d in full_diffs]
                    record = {
                        "scale": scale,
                        "width": width,
                        "flip": flip,
                        "roiPixels": int(roi.sum()),
                        "orangePixels": int(warm.sum()),
                        "changed": [int(d.sum()) for d in diffs],
                        "outsideFirebox": [int((d & ~roi).sum()) for d in full_diffs],
                        "changedOrange": [int((d & warm).sum()) for d in diffs],
                    }
                    cases.append(record)
                    score = (
                        sum(record["changed"]),
                        sum(record["changedOrange"]),
                        sum(record["outsideFirebox"]),
                    )
                    if score > best:
                        best = score
                        ys, xs = np.nonzero(roi)
                        crop = (
                            max(0, xs.min() - 4),
                            max(0, ys.min() - 4),
                            xs.max() + 5,
                            ys.max() + 5,
                        )
                        panels = [Image.fromarray(a) for a in (baseline, regular, halo)]
                        for d in diffs:
                            overlay = np.zeros_like(baseline)
                            overlay[roi] = [60, 65, 75, 255]
                            overlay[d] = [0, 225, 255, 255]
                            overlay[d & warm] = [255, 75, 130, 255]
                            panels.append(Image.fromarray(overlay))
                        outline = Image.fromarray(baseline).getbbox()
                        marks = []
                        for d in full_diffs:
                            overlay = baseline.copy()
                            overlay[d & ~roi] = [45, 218, 249, 255]
                            overlay[d & roi] = [255, 50, 129, 255]
                            marked = Image.fromarray(overlay)
                            ImageDraw.Draw(marked).rectangle(
                                (xs.min(), ys.min(), xs.max(), ys.max()),
                                outline="#fff065",
                            )
                            marks.append(marked)
                        displayed = (
                            record,
                            panels,
                            crop,
                            [Image.fromarray(baseline)] + marks,
                            outline,
                        )
        rec, panels, crop, marks, outline = displayed
        for j, (im, label) in enumerate(
            zip(marks, ["R454", "Regular delta", "Halo 2px delta"])
        ):
            tile = im.crop(outline)
            tile = tile.resize(
                (tile.width * 2, tile.height * 2), Image.Resampling.NEAREST
            )
            tile.thumbnail((192, 170), Image.Resampling.NEAREST)
            overview.paste(
                tile, (j * 200 + (200 - tile.width) // 2, row * 200 + 24), tile
            )
            labels.text((j * 200 + 3, row * 200 + 4), pose + " " + label, fill="white")
        for j, (img, label) in enumerate(
            zip(
                panels,
                ["R454", "Candidate", "Halo 2px", "Candidate delta", "Halo delta"],
            )
        ):
            tile = img.crop(crop)
            tile = tile.resize(
                (tile.width * 3, tile.height * 3), Image.Resampling.NEAREST
            )
            tile.thumbnail((165, 117), Image.Resampling.NEAREST)
            sheet.paste(tile, (j * 172 + (170 - tile.width) // 2, row * 165 + 37), tile)
            draw.text((j * 172 + 4, row * 165 + 17), label, fill="white")
        draw.text(
            (4, row * 165),
            f"{pose}   width {rec['width']}  zoom {rec['scale']}  flip {rec['flip']}",
            fill="#ffe29d",
        )
        metrics[pose] = {"displayed": rec, "samples": cases}
        art.profiles[PROFILE] = grids[0]
    sheet.save(output / "lantern-firebox-detail.png")
    overview.save(output / "lantern-firebox-context.png")
    (output / "lantern-firebox-detail.json").write_text(
        json.dumps(metrics, indent=2) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ["gil", "inputs", "output"]:
        p.add_argument(key, type=Path)
    args = p.parse_args()
    audit(args.gil, args.inputs, args.output)
