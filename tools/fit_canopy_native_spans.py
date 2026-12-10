"""Fit rows against both neighbours using the native equal-span vertical merge rule."""

import argparse
import base64
import copy
import json
import zlib
from hashlib import sha256
from pathlib import Path

import numpy as np
from audit_boss_raster import compare, render, runs
from audit_chapter_h48_budget import (
    ASSETS,
    FILES,
    PROFILE,
    ROOT,
    encode,
    pixels,
    protected,
)
from numba import njit
from PIL import Image
from scipy.ndimage import binary_dilation, convolve
from skimage.color import deltaE_ciede2000, rgb2lab


@njit(cache=True)
def row_solution(cost, above, below):
    width, colors = cost.shape
    # A segment continued from above or into the row below saves one native rectangle.
    left = np.zeros((width, 2), np.int32)
    right = np.zeros((width, 2), np.int32)
    for k, neighbour in enumerate((above, below)):
        pos = 0
        while pos < width:
            end = pos + 1
            while end < width and neighbour[end] == neighbour[pos]:
                end += 1
            left[pos:end, k] = pos
            right[pos:end, k] = end
            pos = end
    best = np.full((width + 1, colors), 1e12)
    pred = np.zeros((width + 1, colors, 2), np.int32)
    best[0, :] = 0.0
    for start in range(width):
        first = np.argmin(best[start])
        other = 1 if first == 0 else 0
        for k in range(colors):
            if k != first and best[start, k] < best[start, other]:
                other = k
        for color in range(colors):
            prev = other if first == color else first
            value = best[start, prev] + (1 if color else 0)
            for x in range(start, width):
                if cost[x, color] >= 1e8:
                    break
                value += cost[x, color]
                score = value
                if color:
                    if (
                        above[x] == color
                        and left[x, 0] == start
                        and right[x, 0] == x + 1
                    ):
                        score -= 1.0
                    if (
                        below[x] == color
                        and left[x, 1] == start
                        and right[x, 1] == x + 1
                    ):
                        score -= 1.0
                if score < best[x + 1, color]:
                    best[x + 1, color] = score
                    pred[x + 1, color, 0], pred[x + 1, color, 1] = start, prev
    assert np.min(best[width]) < 1e8, "unreachable row"
    pos, color = width, np.argmin(best[width])
    out = np.empty(width, np.int16)
    while pos:
        start, prev = pred[pos, color]
        out[start:pos] = color
        pos, color = start, prev
    return out


def optimize(plane, costs):
    g = plane.copy()
    blank = np.full(plane.shape[1], -1, np.int16)
    for iteration in range(6):
        changed = False
        order = range(len(g)) if iteration % 2 == 0 else reversed(range(len(g)))
        for y in order:
            row = row_solution(
                costs[y],
                g[y - 1] if y else blank,
                g[y + 1] if y + 1 < len(g) else blank,
            )
            if not np.array_equal(row, g[y]):
                changed = True
                g[y] = row
        if not changed:
            break
    return g


def fit_pose(name, initial, source, current):
    arr = pixels(source)
    mask = arr[:, :, 3] > 0
    lock = protected("canopy", name, mask)
    # A narrow guard around the fixed source pixels also protects fractional native placements.
    margin = 4 if name == "sporeRelease" else 2
    guard = mask & binary_dilation(lock, structure=np.ones((3, 3)), iterations=margin)
    colors = np.unique(arr[:, :, :3][mask], axis=0)
    palette = {tuple(v): i + 1 for i, v in enumerate(colors)}

    def plane(pose):
        g = np.zeros(mask.shape, np.int16)
        g[mask] = [palette[tuple(v)] for v in pixels(pose)[:, :, :3][mask]]
        return g

    a, b, p = map(plane, (source, current, initial))
    labs = rgb2lab(colors[None])[0]
    dist = np.zeros((len(colors) + 1, len(colors) + 1))
    dist[1:, 1:] = deltaE_ciede2000(labs[:, None], labs[None, :])
    errors = np.maximum(dist[a], dist[b])

    def evaluate(g, label):
        profile = encode(g, colors)
        trial = {**initial, "profile": {**initial["profile"], PROFILE: profile}}
        restored = render(profile, runs(profile))
        # Decode the raw bitmap independently of the game's rectangle representation.
        raw = np.frombuffer(
            zlib.decompress(base64.b64decode(profile["data"]), wbits=-15), np.uint8
        )
        palette_bytes = profile["colors"] * 3
        rgba = np.zeros((profile["colors"] + 1, 4), np.uint8)
        rgba[1:, :3] = raw[:palette_bytes].reshape(-1, 3)
        rgba[1:, 3] = 255
        assert np.array_equal(restored, rgba[raw[palette_bytes:].reshape(mask.shape)])
        assert np.array_equal(restored[lock], arr[lock]) and np.array_equal(
            restored[:, :, 3], arr[:, :, 3]
        )
        gates = [compare(base, trial, PROFILE)[0] for base in (source, current)]
        passed = all(
            v for k in gates for key, v in k["checks"].items() if key != "rectangles"
        )
        return trial, {
            "label": label,
            "runs": len(runs(profile)),
            "passVisual": passed,
            "colorsP95": [k["deltaEP95"] for k in gates],
            "colorsMedian": [k["deltaEMedian"] for k in gates],
            "guardMargin": margin,
            "rgbaEqualLocked": int(lock.sum()),
            "transparentCells": int((~mask).sum()),
            "decodedRGBAEqualsRectangles": True,
            "rgbaSha256": sha256(restored.tobytes()).hexdigest(),
        }

    best, row = evaluate(p, "previous")
    rows = [row]
    # Gate quantiles are evaluated on the display-sized image. Count the display
    # samples represented by each palette cell before allocating the 5% tail.
    h, w = a.shape
    ids = np.arange(h * w, dtype=np.int32).reshape(h, w)
    samples = np.asarray(
        Image.fromarray(ids).resize(tuple(source["box"][2:]), Image.Resampling.NEAREST)
    )
    weight = np.bincount(samples.ravel(), minlength=h * w).reshape(h, w)
    yy, xx = np.indices(mask.shape)
    for penalty in (1.0, 0.95, 0.90, 0.85, 0.8, 0.7, 0.6, 0.3, 0.0):
        # Penalize the existing median/P95 bands. Re-evaluate both references at the actual display size.
        cost = 0.006 * errors + 0.11 * (errors > 3.45) + penalty * (errors > 8.99)
        cost[errors > 20] = 1e9
        cost[~mask, :] = 1e9
        cost[:, :, 0] = np.where(mask, 1e9, 0.0)
        # Match the shipped image in the guard; the original core remains exact.
        gy, gx = np.nonzero(guard)
        cost[gy, gx, :] = 1e9
        cost[gy, gx, b[gy, gx]] = 0.0
        solution = optimize(p, cost)
        variants = [(f"row-{penalty}", solution)]
        if penalty < 1.0:
            over = (errors[yy, xx, solution] > 8.99) & mask
            support = np.zeros_like(a)
            for color in range(1, len(colors) + 1):
                same = solution == color
                support[same] = convolve(
                    same.astype(np.int16),
                    np.ones((3, 3), np.int16),
                    mode="constant",
                )[same]
            oy, ox = np.nonzero(over & ~guard)
            for fraction in (0.042, 0.048):
                # Refit the entire row after limiting the high-error pixels. This
                # recovers alignments lost by replacing individual errors in isolation.
                order = np.argsort(
                    -(support[oy, ox] + errors[oy, ox, solution[oy, ox]] * 0.03)
                    / (weight[oy, ox] + 0.3),
                    kind="stable",
                )
                budget = fraction * weight[mask].sum() - weight[over & guard].sum()
                take = order[np.cumsum(weight[oy[order], ox[order]]) <= budget]
                tail = guard | ((errors[:, :, 1:].min(axis=2) > 8.99) & mask)
                tail[oy[take], ox[take]] = True
                bounded = cost.copy()
                bounded[(errors > 8.99) & ~tail[:, :, None]] = 1e9
                variants.append(
                    (f"row-{penalty}-tail-{fraction}", optimize(solution, bounded))
                )
        for label, g in variants:
            test, rec = evaluate(g, label)
            rows.append(rec)
            if rec["passVisual"] and rec["runs"] < row["runs"]:
                best, row = test, rec
    return best, {"best": row, "trials": rows}


def run(out):
    orig, shipped = [json.loads((ASSETS / n).read_bytes()) for n in FILES["canopy"]]
    prior = json.loads(
        (ROOT / "evidence/chapter-h48-budget/canopy-h48.json").read_bytes()
    )
    picked = copy.deepcopy(prior)
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, initial in prior["poses"].items():
        source = orig["poses"][name]
        current = shipped["poses"][name]
        picked["poses"][name], report[name] = fit_pose(name, initial, source, current)
        print(name, report[name]["best"], flush=True)
    (out / "canopy-h48.json").write_text(
        json.dumps(picked, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
    )
    (out / "search.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    run(p.parse_args().out)
