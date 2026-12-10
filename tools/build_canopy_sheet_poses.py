"""Sample the supplied canopy fungus sheet into the game's indexed pose data."""
import argparse
import base64
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import zlib

from PIL import Image


CROPS = {
    "idle": (628, 25, 914, 241),
    "sporeWarning": (264, 944, 379, 1055),
    "sporeRelease": (499, 939, 635, 1055),
    "jump": (804, 940, 938, 1038),
    "landing": (1022, 942, 1166, 1055),
    "recover": (1267, 946, 1419, 1055),
}
# Omit the gold marker centers so the four game particles can move independently.
MOTES = {
    "idle": ((757, 53, 11), (797, 39, 11), (736, 65, 9)),
    "sporeWarning": ((318, 966, 7), (301, 969, 7)),
    "sporeRelease": ((574, 956, 7), (558, 966, 7)),
    "jump": ((882, 944, 7), (863, 945, 6), (873, 950, 6)),
    "landing": ((1107, 961, 7), (1085, 964, 7), (1098, 971, 6)),
    "recover": ((1338, 960, 7), (1360, 962, 7), (1351, 969, 5)),
}
PROFILES = {"legacy": (159, 149, 32), "h48c32": (120, 112, 32), "h32c16": (79, 74, 16)}


def body_pixels(sheet, box, motes):
    left, top, right, bottom = box
    colors = {
        (x, y): sheet.getpixel((x, y))
        for y in range(top, bottom)
        for x in range(left, right)
    }
    remaining = {
        (x, y) for (x, y), color in colors.items()
        if min(color) < 212
        and not (color[0] >= 194 and color[1] >= 134 and color[0] >= color[1]
                 and any((x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2 for cx, cy, radius in motes))
    }
    parts = []
    while remaining:
        first = remaining.pop()
        part, todo = {first}, deque([first])
        while todo:
            x, y = todo.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                point = (x + dx, y + dy)
                if point in remaining:
                    remaining.remove(point)
                    part.add(point)
                    todo.append(point)
        parts.append(part)
    body = max(parts, key=len)
    assert len(body) > 1000
    return body, colors


def sample_pose(sheet, bounds, motes, profiles=PROFILES, display_box=(0, 0, 159, 149),
                color_transform=None):
    body, colors = body_pixels(sheet, bounds, motes)
    left, top = min(x for x, _ in body), min(y for _, y in body)
    right, bottom = max(x for x, _ in body) + 1, max(y for _, y in body) + 1
    floor = bottom - max(2, round((bottom - top) * 0.04))
    feet = [x for x, y in body if y >= floor]
    anchor = ((min(feet) + max(feet) + 1) / 2 - left) / (right - left)
    if color_transform:
        colors = {point: color_transform(point, colors[point], body, (left, top, right, bottom))
                  for point in body}
    poses = {}
    for name, (width, height, limit) in profiles.items():
        points = [
            (int(left + (x + 0.5) * (right - left) / width),
             int(top + (y + 0.5) * (bottom - top) / height))
            for y in range(height) for x in range(width)
        ]
        pixels = [colors[p] for p in points if p in body]
        strip = Image.new("RGB", (len(pixels), 1))
        strip.putdata(pixels)
        quantized = strip.quantize(colors=limit, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        palette = quantized.getpalette()
        samples = quantized.tobytes()
        keys = sorted(set(samples))
        remap = {color: i + 1 for i, color in enumerate(keys)}
        values = iter(samples)
        plane = bytes(remap[next(values)] if p in body else 0 for p in points)
        palette_bytes = [bytes(palette[k * 3:k * 3 + 3]) for k in keys]
        compact = zlib.compress(b"".join(palette_bytes) + plane, level=9, wbits=-15)
        poses[name] = {
            "width": width,
            "height": height,
            "colors": len(palette_bytes),
            "data": base64.b64encode(compact).decode("ascii"),
        }
        assert any(plane[-width:]) and max(plane) <= len(keys)
    return {"anchorX": anchor, "box": list(display_box), "profile": poses, "sheetRegion": list(bounds)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with Image.open(args.sheet) as original:
        assert original.size == (1448, 1086)
        sheet = original.convert("RGB")
    art = {name: sample_pose(sheet, bounds, MOTES[name]) for name, bounds in CROPS.items()}
    data = {
        "sourceSheet": args.sheet.name,
        "sourceSha256": sha256(args.sheet.read_bytes()).hexdigest(),
        "poses": art,
    }
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
