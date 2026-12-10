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
        "poses": {name: sample_pose(sheet, crop, (), PROFILES, DISPLAY_BOX) for name, crop in CROPS.items()},
    }
    args.output.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
