"""Pack the watchtower chief and its separately drawn shield."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image

from build_canopy_sheet_poses import sample_pose


POSES = {
    "idle": ((412,510,540,600), (105,111)),
    "brace": ((1218,515,1344,600), (108,100)),
    "raise": ((566,480,692,600), (110,126)),
    "swing": ((856,511,1027,600), (129,108)),
    "stagger": ((1074,514,1196,600), (109,98)),
    "shield": ((853,691,966,795), (43,66)),
    "scuffed": ((985,689,1097,794), (43,66)),
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    with Image.open(args.sheet) as source:
        assert source.size==(1536,1024)
        sheet=source.convert("RGB")
    poses={}
    for name,(area,(width,height)) in POSES.items():
        profiles={
            "legacy":(width,height,32),
            "h48c32":(round(width*.68),round(height*.68),32),
            "h32c16":(round(width*.49),round(height*.49),16),
        }
        poses[name]=sample_pose(sheet,area,(),profiles,(0,0,width,height))
    data={"sourceSheet":args.sheet.name,"sourceSha256":sha256(args.sheet.read_bytes()).hexdigest(),"poses":poses}
    args.output.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")


if __name__=="__main__":
    main()
