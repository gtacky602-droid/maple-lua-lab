"""Prepare the stone quarry keeper poses and clear their separate lamp windows."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from build_canopy_sheet_poses import body_pixels, sample_pose


# Dimensions are display pixels. The shoulder coordinates follow each pose.
POSES = {
    "idle": ((403, 101, 654, 253), (146, 140), ((.218,.322),(.795,.322))),
    "dormant": ((414, 359, 542, 430), (138, 85), ((.291,.355),(.491,.318))),
    "wake": ((883, 340, 982, 430), (122, 132), ((.326,.319),(.53,.275))),
    "windup": ((1300, 345, 1400, 429), (121, 124), ((.28,.437),(.431,.372))),
    "strike": ((640, 497, 710, 568), (132, 130), ((.751,.499),(.637,.367))),
    "stagger": ((1400, 513, 1512, 570), (138, 95), ((.362,.303),(.554,.28))),
}


def unlit_windows(sheet, crop, sockets):
    body, _ = body_pixels(sheet, crop, ())
    l, t = min(x for x,_ in body), min(y for _,y in body)
    w, h = max(x for x,_ in body)+1-l, max(y for _,y in body)+1-t
    sprite = sheet.copy()
    for x,y in body:
        if not any(abs((x-l)/w-u)<.085 and abs((y-t)/h-v)<.09 for u,v in sockets):
            continue
        red,green,blue=sheet.getpixel((x,y))
        if green>105 and green>=blue+14 and green>=red-15:
            sprite.putpixel((x,y),(max(51,red//3),max(48,green//3),max(40,blue//3)))
    return sprite


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    with Image.open(args.sheet) as original:
        assert original.size==(1536,1024)
        sheet=original.convert("RGB")
    poses={}
    for name,(crop,(width,height),sockets) in POSES.items():
        profiles = {"legacy": (width,height,32), "h48c32": (round(width*.66),round(height*.66),32),
                    "h32c16": (round(width*.49),round(height*.49),16)}
        poses[name]=sample_pose(unlit_windows(sheet,crop,sockets),crop,(),profiles,(0,0,width,height))
    data={"sourceSheet":args.sheet.name,"sourceSha256":sha256(args.sheet.read_bytes()).hexdigest(),"poses":poses}
    args.output.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")


if __name__=="__main__":
    main()
