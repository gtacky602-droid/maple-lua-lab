"""Convert the chapter lantern's authored side views to indexed game art."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from build_canopy_sheet_poses import sample_pose


CROPS = {
    "idle": (635, 25, 877, 235),
    "fold": (226, 973, 366, 1056),
    "swayLeft": (388, 942, 507, 1056),
    "swayRight": (538, 944, 641, 1056),
    "cracked": (685, 941, 856, 1056),
    "settled": (916, 964, 1092, 1056),
}
DISPLAY_BOX = (0, 0, 69, 86)
PROFILES = {"legacy": (69, 86, 32), "h48c32": (52, 65, 32), "h32c16": (34, 43, 16)}


# These regions follow the firebox in each drawing, including the angled final pose.
FIREBOXES = {
    "idle": (.24, .43, .41, .68),
    "swayLeft": (.33, .46, .67, .68),
    "swayRight": (.19, .47, .57, .73),
    "cracked": (.29, .55, .55, .74),
}


def light_lantern(pose, point, color, body, bounds):
    x, y = point
    left, top, right, bottom = bounds
    u, v = (x-left)/(right-left), (y-top)/(bottom-top)
    red, green, blue = color
    if pose in FIREBOXES:
        u0, v0, u1, v1 = FIREBOXES[pose]
        if u0 <= u <= u1 and v0 <= v <= v1 and red > green+16 and green > blue+12:
            return min(255,red+51), min(237,green+37), min(153,blue+12)
    stone = blue >= green+4 and red <= blue+42
    if not stone:
        return color
    edge = any((x+dx,y+dy) not in body for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)))
    # Catch light under the roof and around the window, with enough separation
    # from the cave for the roof, stone steps and base to stay legible.
    lift = 26 if pose != "settled" else 12
    if edge and v < .9:
        lift += 30 if pose != "settled" else 14
    reflected = pose in FIREBOXES and .43 < v < .79
    if reflected:
        lift += 9
    return min(255,red+lift+(12 if reflected else 0)), min(255,green+lift), min(255,blue+lift)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with Image.open(args.sheet) as original:
        assert original.size == (1448, 1086)
        sheet = original.convert("RGB")
    data = {
        "sourceSheet": args.sheet.name,
        "sourceSha256": sha256(args.sheet.read_bytes()).hexdigest(),
        "poses": {name: sample_pose(sheet, crop, (), PROFILES, DISPLAY_BOX,
                              lambda point, color, body, bounds: light_lantern(name,point,color,body,bounds))
                  for name, crop in CROPS.items()},
    }
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
