"""Compare chapter-boss h48 palettes at the shipped resolution; exports isolated candidates."""

import argparse
import base64
import copy
import json
from pathlib import Path
import zlib

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation, binary_erosion
from skimage.color import rgb2lab, deltaE_ciede2000

from audit_boss_raster import compare, profiles, render, runs
from build_lantern_sheet_poses import FIREBOXES
from canopy_protected_cleanup import locked_mask

ROOT = Path(__file__).resolve().parents[1]
PROFILE = "h48c32"
ASSETS = ROOT / "assets"
FILES = {
    "canopy": (
        "canopy-fungus-sheet-poses-v2.json",
        "canopy-fungus-sheet-poses-v2-protected.json",
    ),
    "lantern": (
        "lantern-chapter-sheet-poses-v1.json",
        "lantern-chapter-sheet-poses-v1.json",
    ),
}


def protected(boss, pose, mask):
    if boss == "canopy":
        return locked_mask(pose, mask)
    flags = mask & ~binary_erosion(mask, structure=np.ones((3, 3)))
    h, w = mask.shape
    if pose in FIREBOXES:
        x0, y0, x1, y1 = FIREBOXES[pose]
        flags[
            int(y0 * h) : int(np.ceil(y1 * h)), int(x0 * w) : int(np.ceil(x1 * w))
        ] = True
    last = np.nonzero(mask.any(axis=1))[0][-1]
    flags[max(0, last - 1) :] = True
    return flags & mask


def encode(indices, colors):
    body = colors.tobytes() + indices.astype("uint8").tobytes()
    return dict(
        width=indices.shape[1],
        height=indices.shape[0],
        colors=len(colors),
        data=base64.b64encode(zlib.compress(body, level=9, wbits=-15)).decode("ascii"),
    )


def pixels(p):
    g = profiles(p)[PROFILE]
    return render(g, runs(g))


def solve_row(cost, penalty):
    width, labels = cost.shape
    indices = np.arange(labels)
    parent = np.empty((width, labels), dtype=np.int16)
    acc = cost[0].copy()
    for x in range(1, width):
        smallest = int(np.argmin(acc))
        keep = acc <= acc[smallest] + penalty
        parent[x] = np.where(keep, indices, smallest)
        acc = np.minimum(acc, acc[smallest] + penalty) + cost[x]
    result = np.empty(width, dtype=np.int16)
    result[-1] = np.argmin(acc)
    for x in range(width - 1, 0, -1):
        result[x - 1] = parent[x, result[x]]
    return result


def generate(boss, pose, original, release, settings, halo=0):
    a, b = pixels(original), pixels(release)
    assert np.array_equal(a[:, :, 3], b[:, :, 3])
    mask = a[:, :, 3] > 0
    lock = protected(boss, pose, mask)
    if halo:
        lock = mask & binary_dilation(lock, structure=np.ones((3, 3)), iterations=halo)
    colors, aa = np.unique(a[:, :, :3][mask], axis=0, return_inverse=True)
    lookup = {tuple(rgb): i + 1 for i, rgb in enumerate(colors)}
    src = np.zeros(mask.shape, dtype=np.int16)
    src[mask] = aa.reshape(-1) + 1
    prev = np.zeros_like(src)
    prev[mask] = [lookup[tuple(c)] for c in b[:, :, :3][mask]]
    assert np.array_equal(
        src[protected(boss, pose, mask)], prev[protected(boss, pose, mask)]
    )
    lab = rgb2lab(colors[None])[0]
    dist = np.zeros((len(colors) + 1, len(colors) + 1))
    dist[1:, 1:] = deltaE_ciede2000(lab[:, None], lab[None, :])
    d0, d1 = dist[src], dist[prev]
    d = np.maximum(d0, d1)
    result = []
    for label, threshold, tail, edge in settings:
        # Work on the original display palette; both references bound every candidate color.
        unary = (
            np.minimum(d, 30) * 0.045
            + (d > 3.45) * 0.34
            + (d > threshold) * tail
            + (np.maximum(d - threshold, 0) * 0.2)
        )
        unary[d > 18] = 1e6
        unary[:, :, 0] = np.where(mask, 1e6, 0)
        unary[~mask, 1:] = 1e6
        unary[lock, :] = 1e6
        y, x = np.nonzero(lock)
        unary[y, x, prev[y, x]] = 0
        indices = prev.copy()
        choices = np.arange(len(colors) + 1)
        for sweep in range(4):
            order = range(len(mask)) if sweep % 2 == 0 else reversed(range(len(mask)))
            for y in order:
                terms = unary[y].copy()
                for n in (y - 1, y + 1):
                    if 0 <= n < len(mask):
                        terms += edge * (indices[n, :, None] != choices[None, :])
                indices[y] = solve_row(terms, edge)
        assert np.array_equal(indices[lock], prev[lock]) and np.array_equal(
            indices > 0, mask
        )
        if label.startswith("tail"):
            # Preserve the lower cost pixels of the long colour-error tail.
            # The nearest-pixel resized display is separately scored, not assumed to pass.
            y, x = np.nonzero(mask & ~lock)
            errors = d[y, x, indices[y, x]]
            over = np.where(errors > 8.999)[0]
            retain = round(mask.sum() * 0.039)
            if len(over) > retain:
                reject = over[np.argsort(errors[over], kind="stable")[retain:]]
                yy, xx = y[reject], x[reject]
                permitted = np.where(d[yy, xx] <= 8.999, 0, 1e6)
                votes = d[yy, xx] * 0.04
                padded = np.pad(indices, 1)
                for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    votes += padded[yy + 1 + dy, xx + 1 + dx, None] != choices
                permitted[:, 0] = 1e6
                indices[yy, xx] = (permitted + votes).argmin(axis=1)
        item = copy.copy(release)
        item["profile"] = {PROFILE: encode(indices, colors)}
        m, _ = compare(original, item, PROFILE)
        n, _ = compare(release, item, PROFILE)
        result.append((label, item, m, n))
    from h48_run_cost import improve_runs, starts_on_row

    for mx, tail in [(8.99, 0.0), (13.0, 0.04), (16.0, 0.047)]:
        grid = improve_runs(src, prev, prev, lock, dist, mx, tail)
        assert np.array_equal(grid[lock], prev[lock]) and np.array_equal(grid > 0, mask)
        item = copy.copy(release)
        item["profile"] = {PROFILE: encode(grid, colors)}
        m, _ = compare(original, item, PROFILE)
        n, _ = compare(release, item, PROFILE)
        assert m["rectanglesAfter"] == sum(
            starts_on_row(grid, y) for y in range(grid.shape[0])
        )
        result.append((f"runs-{mx}-{tail}", item, m, n))
    return result, lock


def evaluate(boss, out, settings, halo=0):
    orig, baseline = [
        json.loads((ASSETS / f).read_text(encoding="utf8")) for f in FILES[boss]
    ]
    candidate = copy.deepcopy(baseline)
    report = {}
    panels = []
    for key, base in baseline["poses"].items():
        source = orig["poses"][key]
        options, lock = generate(boss, key, source, base, settings, halo)
        release, _ = compare(source, base, PROFILE)
        options.insert(0, ("shipped", base, release, compare(base, base, PROFILE)[0]))

        def visual(m):
            return all(v for k, v in m["checks"].items() if k != "rectangles")

        valid = [o for o in options if visual(o[2]) and visual(o[3])]
        # Keep the most faithful passing candidate when the rectangle budget is attainable.
        budget = [o for o in valid if o[2]["rectanglesAfter"] <= 1200]
        pick = (
            min(
                budget,
                key=lambda o: (
                    max(o[2]["deltaEP95"], o[3]["deltaEP95"]),
                    o[2]["changedCanvasPixels"],
                ),
            )
            if budget
            else min(valid, key=lambda o: o[2]["rectanglesAfter"])
        )
        label, item, m, n = pick
        candidate["poses"][key]["profile"][PROFILE] = profiles(item)[PROFILE]
        ref, view, delta = compare(base, item, PROFILE)[1]
        blocks = [Image.fromarray(p) for p in (ref, view, delta)]
        board = Image.new("RGB", (ref.shape[1] * 3, ref.shape[0] + 20), "#34353d")
        for i, im in enumerate(blocks):
            board.paste(im, (i * ref.shape[1], 20), im)
        ImageDraw.Draw(board).text(
            (4, 1), f"{key}  {label}  {m['rectanglesAfter']}", fill="white"
        )
        panels.append(board)
        report[key] = {
            "selected": label,
            "lockedPixels": int(lock.sum()),
            "original": m,
            "shipped": n,
            "variants": {
                v[0]: [
                    v[2]["rectanglesAfter"],
                    v[2]["deltaEMedian"],
                    v[2]["deltaEP95"],
                    v[3]["deltaEMedian"],
                    v[3]["deltaEP95"],
                ]
                for v in options
            },
        }
        print(
            boss,
            key,
            label,
            m["rectanglesAfter"],
            m["deltaEP95"],
            n["deltaEP95"],
            flush=True,
        )
    dst = out / (boss + "-h48.json")
    dst.write_text(
        json.dumps(candidate, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf8",
    )
    board = Image.new(
        "RGB", (max(b.width for b in panels), sum(b.height for b in panels)), "#34353d"
    )
    y = 0
    for b in panels:
        board.paste(b, (0, y))
        y += b.height
    board.save(out / (boss + "-display.png"))
    (out / (boss + "-metrics.json")).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boss", choices=FILES)
    parser.add_argument("--halo", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    settings = [
        (f"d{d}-p{p}-e{e}", d, p, e)
        for d, p, e in [
            (3, 8, 0.35),
            (5, 6, 0.55),
            (7, 5, 0.9),
            (8.7, 6, 1.2),
            (8.7, 3, 2),
            (8.7, 2, 3),
            (8.7, 1, 5),
        ]
    ]
    if args.boss == "canopy":
        settings.extend((f"tail-{e}", 8.95, 1, e) for e in [2, 4, 8, 14])
    evaluate(args.boss, args.output, settings, args.halo)
