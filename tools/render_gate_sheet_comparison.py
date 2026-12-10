"""Make the reference / in-game before and after contact sheet."""
import argparse,hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

def main():
    parser=argparse.ArgumentParser();parser.add_argument('sheet',type=Path);a=parser.parse_args()
    out=Path(__file__).resolve().parents[1]/'evidence/gate-moving-pieces'
    sheet=Image.open(a.sheet).convert('RGB');w,h=sheet.size
    canvas=Image.new('RGB',(940,940),'#232334');draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype('C:/Windows/Fonts/meiryo.ttc',17)
    draw.text((12,7),'順14の動作見本　左から上げ足、踏み込み、戻り',font=font,fill='#ffffff')
    reference=sheet.crop((0,int(h*.08),int(w*.687),int(h*.39)))
    reference.thumbnail((910,190))
    canvas.paste(reference,(12,38))
    draw.text((12,235),'R504 → R505　同じコマの左が変更前、右が変更後。判定枠と床線は同じ位置。',font=font,fill='white')
    examples=[('WT01',1,'上げ足　60'),('WT01',2,'1歩目　72'),('WT01',5,'2歩目　132'),('WT01',8,'3歩目　204'),('WT02',2,'跳馬　236'),('WT03',1,'WT04戦車　122')]
    for i,(move,row,label) in enumerate(examples):
        src=Image.open(out/f'packed-{move}.png')
        x=470*(i%2);y=275+217*(i//2)
        draw.text((x+7,y),label,font=font,fill='#f0d99d')
        canvas.paste(src.crop((0,row*188,468,row*188+188)),(x,y+25))
    canvas.save(out/'reference-comparison.png')
    (out/'reference.json').write_text(json.dumps(dict(name=a.sheet.name,sha256=hashlib.sha256(a.sheet.read_bytes()).hexdigest(),size=[w,h],use='animation reference; the source image is not a runtime asset'),ensure_ascii=False,indent=2)+'\n','utf8')
if __name__=='__main__':main()
