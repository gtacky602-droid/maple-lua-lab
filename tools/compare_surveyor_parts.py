"""Check simulation parity and measure actual colored lens/weight movement in the isolated figure."""

import argparse, gzip, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw


def analyze(base, after, out):
    report = {}
    atlas = Image.new("RGB", (1000, 4 * 191), "#252d38")
    draw = ImageDraw.Draw(atlas)
    for idx, kind in enumerate(["web", "native"]):
        sides = [
            base.with_name(base.name + "-" + kind),
            after.with_name(after.name + "-" + kind),
        ]
        before, new = [json.loads((s / "report.json").read_text()) for s in sides]
        assert (
            before["traceSha256"] == new["traceSha256"]
            and before["rows"] == new["rows"] == 3634
        )
        assert before["maxPulseRects"] == 0 and new["maxPulseRects"] == 30
        assert [x["tick"] for x in before["samples"]] == [
            x["tick"] for x in new["samples"]
        ]
        summaries = []
        for rid, (move, ticks, roi) in enumerate(
            [
                ("TS01", (48, 60), (45, 50, 90, 120)),
                ("TS04", (75, 87), (35, 108, 80, 160)),
            ]
        ):
            states = []
            for j, side in enumerate(sides):
                for k, t in enumerate(ticks):
                    im = Image.open(side / f"body-{move}-{t}.png").convert("RGB")
                    a = np.asarray(im.crop(roi), dtype=int)
                    r, g, b = a.transpose(2, 0, 1)
                    mask = (
                        (g > 160) & (b > 135) & (b > r + 5)
                        if move == "TS01"
                        else (r > 100) & (r > g + 16) & (g > b + 10)
                    )
                    y, x = np.where(mask)
                    assert len(x) > 10
                    states.append(
                        {
                            "stage": ["R503", "R504"][j],
                            "t": t,
                            "n": len(x),
                            "centroid": [
                                round(roi[0] + x.mean(), 2),
                                round(roi[1] + y.mean(), 2),
                            ],
                        }
                    )
                    row = idx * 2 + rid
                    col = j * 2 + k
                    atlas.paste(im, (250 * col, 191 * row + 20))
                    draw.text(
                        (250 * col + 3, 191 * row + 4),
                        f"{kind} / {move} / {['R503', 'R504'][j]} frame {t}",
                        fill="white",
                    )
            summaries.append({"move": move, "position": states})
        pulse = json.loads(gzip.decompress((sides[1] / "pulse.json.gz").read_bytes()))
        colors = sorted({c for row in pulse if row[3] for c in row[4]})
        report[kind] = {
            "samplesPerStage": len(new["samples"]),
            "traceSha256": new["traceSha256"],
            "poses": summaries,
            "pulseColors": colors,
            "pulseFrames": len(pulse),
            "before": before["samples"],
            "after": new["samples"],
            "pulseSha": new["pulseSha"],
        }
    assert report["native"]["traceSha256"] == report["web"]["traceSha256"]
    assert report["native"]["pulseSha"] == report["web"]["pulseSha"]
    out.mkdir(parents=True, exist_ok=True)
    atlas.save(out / "instrument-poses.png")
    waves = Image.new("RGB", (960, 5 * 125), "#252d38")
    d = ImageDraw.Draw(waves)
    for i, (prefix, t) in enumerate(
        [("R503", 52), ("R504", 52), ("R503", 64), ("R504", 64), ("R504", 83)]
    ):
        root = base if prefix == "R503" else after
        im = Image.open(root.with_name(root.name + "-native") / f"full-TS03-{t}.png")
        waves.paste(im.crop((0, 392, 960, 492)), (0, 125 * i + 23))
        d.text((5, 125 * i + 4), f"{prefix} / TS03 / tick {t}", fill="white")
    waves.save(out / "water-pulse.png")
    (out / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    analyze(a.before, a.after, a.out)
