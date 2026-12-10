"""Count exact native rectangles before and after palette reduction of the two order-22 poses."""
import argparse
import hashlib
import json
from pathlib import Path
import PIL
from PIL import Image, ImageDraw
from lupa.lua53 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]
CROPS=((548,635,844,813),(908,628,1184,813))
ZERO=(0,0,0,0)
def digest(data):
    return hashlib.sha256(data).hexdigest()

def sample(image,box):
    crop=image.crop(box)
    original_colors=len(set(crop.get_flattened_data()))
    crop.putdata([(255,255,255) if min(rgb)>150 and max(rgb)-min(rgb)<55 else rgb for rgb in crop.get_flattened_data()])
    resized=crop.resize((39,43),Image.Resampling.BOX)
    return [ZERO if min(rgb)>165 and max(rgb)-min(rgb)<62 else (*rgb,255) for rgb in resized.get_flattened_data()],original_colors

def quantize(pixels,palette):
    def nearest(pixel):
        return min(palette,key=lambda color:sum((a-b)**2 for a,b in zip(color,pixel)))
    return [(*nearest(pixel[:3]),255) if pixel[3] else ZERO for pixel in pixels]

def runs(pixels,merge):
    out=[]
    above={}
    for y in range(43):
        x=0
        current={}
        while x<39:
            color=pixels[y*39+x];stop=x+1
            while stop<39 and pixels[y*39+stop]==color:stop+=1
            if color[3]:
                key=(x,stop,color)
                if merge and key in above:
                    run=above[key];run[3]+=1
                else:
                    run=[x,y,stop-x,1,color];out.append(run)
                current[key]=run
            x=stop
        above=current
    return out

def raw(pixels):
    return bytes(v for pixel in pixels for v in pixel)

def restore(rectangles):
    result=[ZERO]*(39*43)
    for x,y,w,h,c in rectangles:
        assert w>0 and h>0 and 0<=x<x+w<=39 and 0<=y<y+h<=43
        for row in range(y,y+h):
            for col in range(x,x+w):
                index=row*39+col
                assert result[index]==ZERO
                result[index]=c
    return result

def analyze(pixels,lua_rects=None):
    horizontal=runs(pixels,False)
    merged=runs(pixels,True)
    if lua_rects is not None: assert merged==lua_rects
    counts=[len(horizontal),len(merged)]
    restored=[restore(horizontal),restore(merged)]
    assert all(v==pixels for v in restored)
    return dict(colorsUsed=len(set(pixels)-{ZERO}),opaquePixels=sum(p[3]>0 for p in pixels),
                rowRectangles=counts[0],mergedRectangles=counts[1],saved=counts[0]-counts[1],
                savedPercent=round(100*(counts[0]-counts[1])/counts[0],2),
                rawRgbaSha256=digest(raw(pixels)),rowRgbaSha256=digest(raw(restored[0])),
                mergedRgbaSha256=digest(raw(restored[1])),mismatchedPixels=0)

p=argparse.ArgumentParser()
p.add_argument("sheet",type=Path)
p.add_argument("out",type=Path)
args=p.parse_args()
with Image.open(args.sheet) as src:
    size=src.size;mode=src.mode;image=src.convert("RGB")
    alpha=src.convert("RGBA").getchannel("A").getextrema()
sheet_hash=digest(args.sheet.read_bytes())
assert sheet_hash=="c12fed2b0318a5655ede076f02caf21b91323b8b1323076b623c00bc735db49c"
crops=[sample(image,b) for b in CROPS]
solid=[p[:3] for pixels,_ in crops for p in pixels if p[3]]
swatches=Image.new("RGB",(len(solid),1));swatches.putdata(solid)
indexed=swatches.quantize(colors=16,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
colors=indexed.getpalette()
palette16=[tuple(colors[k:k+3]) for k in range(0,48,3)]
source=(ROOT/"weekly-signora.lua").read_text(encoding="utf8")
lua=LuaRuntime(unpack_returned_tuples=True)
fragment=source[source.index(" local windColors="):source.index(" local function windBody(")]
table,values=lua.execute(fragment+"\nreturn windPoses,windColors")
palette6=[tuple(bytes.fromhex(color[1:])) for color in values.values()]
report=dict(sheet=dict(name=args.sheet.name,size=size,colorMode=mode,rgbColors=len(set(image.get_flattened_data())),alphaRange=alpha,sha256=sheet_hash),
            extraction=dict(size=[39,43],display=[78,86],pillow=PIL.__version__,hashFormat="unscaled 39x43 RGBA8 row-major, transparent black",
                            palette6=palette6,palette16=palette16,shared16Method="median cut of opaque samples from both poses, nearest RGB, no dithering"),
            poses={})
gallery=Image.new("RGB",(3*180,2*205+24),"#272636")
pen=ImageDraw.Draw(gallery)
for col,title in enumerate(("Full-color BOX sample","Shared 16-color trial","Shipped 6-color Lua")):
    pen.text((col*180+5,4),title,fill="white")
for i,(pixels,crop_colors) in enumerate(crops):
    native=[]
    for v in table[i+1].values():
        xywh=[int(v[k]) for k in (1,2,3,4)]
        assert all(v%2==0 for v in xywh)
        native.append([*(v//2 for v in xywh),(*palette6[int(v[5])-1],255)])
    label="AB"[i]
    report["poses"][label]=dict(sourceBox=CROPS[i],cropRgbColors=crop_colors,
        fullColor=analyze(pixels),flat16=analyze(quantize(pixels,palette16)),
        shipped6=analyze(quantize(pixels,palette6),native),actualLuaRectangles=len(native))
    for col,image_pixels in enumerate((pixels,quantize(pixels,palette16),restore(native))):
        img=Image.frombytes("RGBA",(39,43),raw(image_pixels)).resize((156,172),Image.Resampling.NEAREST)
        pos=(col*180+12,28+i*205)
        gallery.paste(img,pos,img)
        model=report["poses"][label][("fullColor","flat16","shipped6")[col]]
        pen.text((pos[0],pos[1]+175),f"{label}: {model['mergedRectangles']} rectangles",fill="white")
        model["changedOpaquePixelsVsFullColor"]=sum(a!=b for a,b in zip(pixels,image_pixels))
args.out.parent.mkdir(parents=True,exist_ok=True)
gallery.save(args.out.with_suffix(".png"))
args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
for k,r in report["poses"].items():
    print(k,[(m,r[m]["opaquePixels"],r[m]["rowRectangles"],r[m]["mergedRectangles"]) for m in ["fullColor","flat16","shipped6"]],r["shipped6"]["rawRgbaSha256"])
