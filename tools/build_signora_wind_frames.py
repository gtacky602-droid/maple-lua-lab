"""Reduce the two approved order-22 tornado poses to the battle palette."""
import argparse
import hashlib
from pathlib import Path
from PIL import Image

source_hash="c12fed2b0318a5655ede076f02caf21b91323b8b1323076b623c00bc735db49c"
palette=["542136","8d3241","c53e3b","ed6142","fc9f4b","ffd56d"]
colors=[bytes.fromhex(shade) for shade in palette]
parser=argparse.ArgumentParser()
parser.add_argument("sheet",type=Path)
parser.add_argument("module",type=Path)
parser.add_argument("--check",action="store_true")
args=parser.parse_args()
assert hashlib.sha256(args.sheet.read_bytes()).hexdigest()==source_hash
source=Image.open(args.sheet).convert("RGB")
frames=[]
for box in ((548,635,844,813),(908,628,1184,813)):
    crop=source.crop(box)
    for y in range(crop.height):
        for x in range(crop.width):
            pixel=crop.getpixel((x,y))
            if min(pixel)>150 and max(pixel)-min(pixel)<55:
                crop.putpixel((x,y),(255,255,255))
    small=crop.resize((39,43),Image.Resampling.BOX)
    frame=[]
    for y in range(small.height):
        row=[]
        for x in range(small.width):
            pixel=small.getpixel((x,y))
            if min(pixel)>165 and max(pixel)-min(pixel)<62:
                row.append("0")
            else:
                best=min(range(6),key=lambda i:sum((a-b)**2 for a,b in zip(pixel,colors[i])))
                row.append(str(best+1))
        frame.append("".join(row))
    frames.append("[["+ "\n".join(frame)+"]]")
art=" local windColors={"+",".join("'#"+p+"'" for p in palette)+"}\n local windFrames={"+",\n".join(frames)+"}\n"
start=" -- Order 22 tornado palette and poses.\n"
end=" -- End order 22 poses.\n"
text=args.module.read_text(encoding="utf8")
before,content=text.split(start,1)
old,after=content.split(end,1)
if args.check:
    assert old==art
else:
    args.module.write_text(before+start+art+end+after,encoding="utf8")
