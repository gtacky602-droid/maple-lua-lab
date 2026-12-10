"""Offline ordered-rectangle trial with the shipped face, core and outline draws protected."""

import argparse
import base64
import json
import zlib
from hashlib import sha256
from pathlib import Path

import numpy as np
from audit_boss_raster import profiles, render, runs
from audit_chapter_h48_budget import ASSETS, FILES, PROFILE, encode, pixels, protected
from audit_chapter_h48_zoom import board, delta, isolated, native_grid
from measure_canopy_native_cleanup import startup
from rect_decompose import optimize
from scipy.ndimage import binary_dilation


def trial(grid, reserved):
    outside, inside = [], []
    for row in runs(grid):
        x, y, w, h, _ = row
        (outside if reserved[y : y + h, x : x + w].any() else inside).append(row)
    # Leaving full original runs intact lets the game round them at the same positions.
    # Holes left by these runs block the interior optimizer from painting through them.
    merged, method, _ = optimize(
        {"width": grid["width"], "height": grid["height"], "runs": inside}
    )
    new = outside + merged["runs"]
    rgba = render(grid, new)
    assert np.array_equal(rgba, render(grid, runs(grid)))
    data = bytearray()
    for x, y, w, h, color in new:
        data.extend([x, y, w - 1, h - 1])
        data.extend(bytes.fromhex(color[1:]))
    encoded = base64.b64encode(zlib.compress(data, level=9, wbits=-15)).decode()
    return {"width": grid["width"], "height": grid["height"], "runs": new}, {
        "width": grid["width"],
        "height": grid["height"],
        "data": encoded,
        "method": method,
        "lockedRuns": len(outside),
        "totalRuns": len(new),
        "rgbaSHA256": sha256(rgba.tobytes()).hexdigest(),
    }


def run(candidate, gil, out):
    base = json.loads((ASSETS / FILES["canopy"][1]).read_bytes())
    subject = json.loads(candidate.read_bytes())
    ctx, lua, _ = startup(gil)
    variants, report = {}, {}
    for pose, entry in subject["poses"].items():
        grid = profiles(entry)[PROFILE]
        mask = pixels(entry)[:, :, 3] > 0
        lock = protected("canopy", pose, mask)
        art = ctx.C.canopySheetArt[pose]
        control = art.profiles[PROFILE]
        assert len(control.runs) == len(runs(profiles(base["poses"][pose])[PROFILE]))
        # Match the canonical mask projection, including equal-span vertical merging.
        marker = native_grid(
            encode(lock.astype(np.uint8), np.array([[255, 0, 255]], dtype=np.uint8)),
            lua,
        )
        cases = [
            (scale, flip, width)
            for scale in (1.0, 1.5)
            for flip in (False, True)
            for width in (624, 640)
        ]
        refs = [isolated(ctx, lua, art, control, "canopy", *case) for case in cases]
        projected = [
            np.array(isolated(ctx, lua, art, marker, "canopy", *case))[:, :, 3] > 0
            for case in cases
        ]
        options = []
        chosen = None
        for margin in (0, 1, 2, 3, 4, 6):
            g, info = trial(
                grid,
                binary_dilation(lock, structure=np.ones((3, 3)), iterations=margin)
                if margin
                else lock,
            )
            candidate_grid = native_grid(g, lua)
            samples = []
            for case, ref, locked in zip(cases, refs, projected):
                val = isolated(ctx, lua, art, candidate_grid, "canopy", *case)
                difference = (np.array(val) != np.array(ref)).any(axis=2)
                samples.append(
                    dict(
                        scale=case[0],
                        flip=case[1],
                        width=case[2],
                        differentLockedPixels=int((difference & locked).sum()),
                        **delta(ref, val),
                    )
                )
            good = all(
                s["differentLockedPixels"] == 0
                and s["p95"] <= 9
                and s["median"] <= 3.5
                and s["iou"] >= 0.96
                and s["groundPx"] <= 1
                for s in samples
            )
            options.append(
                {
                    "margin": margin,
                    "runs": info["totalRuns"],
                    "passVisual": good,
                    "samples": samples,
                }
            )
            if good and (chosen is None or info["totalRuns"] < chosen["totalRuns"]):
                chosen = dict(info, margin=margin)
        assert chosen is not None, pose
        variants[pose] = chosen
        report[pose] = {
            "selected": {k: v for k, v in chosen.items() if k != "data"},
            "trials": options,
        }
        print(pose, chosen["margin"], chosen["totalRuns"], flush=True)
    (out / "layers.json").write_text(
        json.dumps(variants, separators=(",", ":")) + "\n", encoding="utf8"
    )
    (out / "layer-trials.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


def verify_packed(candidate, gil, out, module):
    from runtime import native

    ctx, lua, _ = startup(gil, module)
    entries = json.loads(candidate.read_bytes())["poses"]
    shipped = json.loads((ASSETS / FILES["canopy"][1]).read_bytes())["poses"]
    layers = json.loads((out / "layers.json").read_bytes())
    receipt = {}
    panels = []
    for pose, entry in entries.items():
        prop = ctx.C.canopySheetArt[pose].profiles[PROFILE]
        rectangles = native(prop.runs)
        rgba = render({"width": prop.width, "height": prop.height}, rectangles)
        assert (
            np.array_equal(rgba, pixels(entry))
            and len(rectangles) == layers[pose]["totalRuns"]
        )
        digest = sha256(rgba.tobytes()).hexdigest()
        assert digest == layers[pose]["rgbaSHA256"]
        receipt[pose] = {
            "rectangles": len(rectangles),
            "transparent": int((rgba[:, :, 3] == 0).sum()),
            "sha256": digest,
        }
        art = ctx.C.canopySheetArt[pose]
        before = native_grid(profiles(shipped[pose])[PROFILE], lua)
        panels.append(
            (
                pose,
                isolated(ctx, lua, art, before, "canopy", 1.0, False, 640),
                isolated(ctx, lua, art, prop, "canopy", 1.0, False, 640),
            )
        )
    (out / "packed-layer-rgba.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf8"
    )
    board(panels, out / "packed-layer-comparison.png", "guarded layers")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate", type=Path)
    p.add_argument("gil", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--verify-packed", type=Path)
    a = p.parse_args()
    if a.verify_packed:
        verify_packed(a.candidate, a.gil.resolve(), a.out, a.verify_packed)
    else:
        run(a.candidate, a.gil.resolve(), a.out)
