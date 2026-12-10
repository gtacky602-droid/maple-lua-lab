"""Keep the R454 protected pixels and compare coarse interiors against the 1200 target."""

import json
from pathlib import Path
import numpy as np
from audit_chapter_h48_budget import ASSETS, FILES, PROFILE, pixels, protected, encode
from audit_boss_raster import compare


def compare_tiles(output):
    old, shipped = [
        json.loads((ASSETS / f).read_text(encoding="utf8")) for f in FILES["canopy"]
    ]
    trials = {}
    for key, source in old["poses"].items():
        base = shipped["poses"][key]
        image = pixels(base)
        mask = image[:, :, 3] > 0
        protected_pixels = protected("canopy", key, mask)
        palette, labels = np.unique(image[:, :, :3][mask], axis=0, return_inverse=True)
        plane = np.zeros(mask.shape, dtype=np.int16)
        plane[mask] = labels.reshape(-1) + 1
        records = []
        for size in (2, 3, 4, 6, 8, 12, 16, 32, 128):
            candidate = plane.copy()
            for y in range(0, len(plane), size):
                for x in range(0, plane.shape[1], size):
                    region = np.s_[y : y + size, x : x + size]
                    eligible = mask[region] & ~protected_pixels[region]
                    cells = plane[region][eligible]
                    if cells.size:
                        candidate[region][eligible] = np.bincount(cells).argmax()
            assert np.array_equal(plane[protected_pixels], candidate[protected_pixels])
            pose = {**base, "profile": {PROFILE: encode(candidate, palette)}}
            a = compare(source, pose, PROFILE)[0]
            b = compare(base, pose, PROFILE)[0]
            records.append(
                dict(
                    tileSize=size,
                    rectangles=a["rectanglesAfter"],
                    originalP95=a["deltaEP95"],
                    shippedP95=b["deltaEP95"],
                    originalMedian=a["deltaEMedian"],
                    shippedMedian=b["deltaEMedian"],
                    maskIou=a["maskIou"],
                    groundPx=a["groundErrorPx"],
                )
            )
        trials[key] = records
    (output / "canopy-size-color-tradeoff.json").write_text(
        json.dumps(trials, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    from sys import argv

    compare_tiles(Path(argv[1]))
