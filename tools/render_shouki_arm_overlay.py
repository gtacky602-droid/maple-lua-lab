"""Draw hit (cyan) and combat contour (magenta) from the measured primitives."""
from pathlib import Path
import json
from PIL import Image,ImageDraw

root=Path(__file__).resolve().parents[1]/'evidence/boss-geometry'
canvas=Image.new('RGB',(960,440))
draw=ImageDraw.Draw(canvas)
for row,variant in enumerate(('baseline','candidate')):
    folder=root/('shouki-arm-'+variant)
    src=Image.open(folder/'foreground.png')
    data=json.loads((folder/'results.json').read_text(encoding='utf8'))['cases']
    for col,(arms,tick) in enumerate([('normal',72),('both',72),('both',168)]):
        x=col*320;y=row*220
        ox=(36,72,120,168).index(tick)*320;oy=0 if arms=='normal' else 196
        canvas.paste(src.crop((ox,oy+16,ox+320,oy+196)),(x,y+38))
        draw.text((x+3,y+4),f'{variant} / {arms} / t={tick}')
        draw.text((x+3,y+19),'hit: cyan | effect: magenta')
        sample=next((s for s in data['WN02-'+arms+'-L']['samples'] if s[0]==tick),None)
        if not sample:continue
        _,hit,visual=sample
        for box,color in [(hit,'aqua'),(visual,'magenta')]:
            if not box:continue
            a,b,c,d=box
            points=(x+a/3,y+38+b/3,x+c/3,y+38+d/3)
            if color=='aqua':draw.rectangle(points,outline=color,width=3)
            else:draw.rectangle(points,outline=color,width=1)
canvas.save(root/'shouki-arm-web'/'overlay.png')
