import json,sys
from PIL import Image,ImageDraw,ImageFont
geo=json.load(open(sys.argv[1],encoding='utf-8')); out=sys.argv[2]; keys=sys.argv[3:]
font=ImageFont.truetype('C:/Windows/Fonts/meiryo.ttc',13)
for k in keys:
    g=geo[k]; sx=4.7 if k=='0' else 6.2
    W=int(180*sx); H=445
    im=Image.new('RGB',(W,H)); d=ImageDraw.Draw(im)
    for r,row in enumerate(g['rows']):
        for c,ch in enumerate(row):
            col=g['palette'][ord(ch)-48]
            d.rectangle([c*sx,r*4.45,(c+1)*sx,(r+1)*4.45],fill=col)
    for p in (g['pins'] or []):
        x,y=p[0]*sx,p[1]*4.45; d.ellipse([x-4,y-4,x+4,y+4],fill='#ffd995',outline='#5a3d20')
        if len(keys)<=2 or len(g['pins'])<40: d.text((x+5,y-8),p[2][:10],fill='#222',font=font)
    im.save(f'{out}/geo-{k}.png')
