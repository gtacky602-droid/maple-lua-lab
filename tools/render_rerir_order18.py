"""Render the shipped claw combo, low kicks and claw rush at both facings."""
import argparse, hashlib, json, tempfile, shutil
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageColor
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from test_weekly_composed_tiles import instrument,pixels
from experience import LEVELS
from runtime import native

SETUP="""function(ctx,k,dir,exp)
 local C=ctx.C;local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,exp,'quest')
 C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
 C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:extreme:troupe')
 local r=s.endgameRun;local a=s.actors[1];s.actors[2].hp=0;a.x,a.y,a.inv=480+dir*180,480,500;r.boss.x=480
 r.stage,r.phase=1,'cast'
 local M=ctx.modules['stygian-rerir-moves']()(C,ctx.modules['stygian-geometry']())
 local c=M.begin(s,r,k);r.cast=c
 return function(t)
  while c.t<t do C.step(s,1/60,{}) end
  local f=C.frame(s,'sprite','h64c32')
  return f,r.boss.x-s.camera,r.boss.y,c.dir
 end
end"""
def foreground(runs,width):
    img=Image.new('RGBA',(width,width*9//16))
    draw=ImageDraw.Draw(img);alphas=Counter();inks=Counter()
    for r in runs.values():
        color=r[5];rgba=ImageColor.getcolor(color,'RGBA');alphas[rgba[3]]+=1
        if color[:7].lower() in ('#be4468','#ff98bd','#ffa7ba','#bb475b'):
            inks[color]=inks[color]+1
        x,y,w,h=(r[i] for i in range(1,5))
        b=[int(v*width/960+.5) for v in (x,y,x+w,y+h)]
        if b[2]>b[0] and b[3]>b[1]:draw.rectangle((b[0],b[1],b[2]-1,b[3]-1),fill=rgba)
    return img,alphas,inks

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('stage',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--overlay',type=Path);a=ap.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    result={}
    whole=Image.new('RGB',(6*240,4*155),'#191821');wd=ImageDraw.Draw(whole)
    grid=Image.new('RGB',(6*160,4*154),'#191821');d=ImageDraw.Draw(grid)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        shutil.copy(a.stage.parent/'work'/a.stage.stem/'work/readback/MapleView.lua',folder)
        if a.overlay:shutil.copy(a.overlay/'MapleLogic013.lua',folder)
        ctx,lua,host=instrument(a.stage,folder)
        for i,(key,dir) in enumerate((('RR01',-1),('RR01',1),('RR02',-1),('RR02',1))):
            frame=lua.eval(SETUP)(ctx,key,dir,LEVELS[192]['maple_reference_total_exp_to_reach'])
            for j,t in enumerate((18,84,120,138,156,192) if key=='RR01' else (0,18,54,66,78,96)):
                f,x,y,face=frame(t);assert face==dir
                rs,w=ctx.fitForeground(f,5504);rgba,alphas,inks=foreground(rs,w);rgb=Image.alpha_composite(Image.new('RGBA',rgba.size,'#1b1e27'),rgba).convert('RGB').resize((960,540),Image.Resampling.NEAREST)
                cx=round(x+dir*32);crop=rgb.crop((cx-80,round(y)-130,cx+80,round(y)+4))
                grid.paste(crop,(j*160,i*154+20));d.text((j*160+2,i*154+2),f'{key} {"L" if dir<0 else "R"} t{t}',fill='white')
                whole.paste(rgb.resize((240,135),Image.Resampling.NEAREST),(j*240,i*155+20))
                wd.text((j*240+3,i*155+2),f'{key} {"L" if dir<0 else "R"} t{t}',fill='white')
                colors={'#ffa7ba','#bb475b'}
                ink=sum(n for n,color in rgba.getcolors(w*w) if '#%02x%02x%02x'%color[:3] in colors)
                result[f'{key}/{dir}/{t}']=dict(width=w,runs=len(rs),bossX=x,direction=face,
                    visibleMarkPixels=ink,runAlphaCounts=dict(alphas),cueRunColors=dict(inks),areas=native(f.endgameRun.areas),cropSHA256=hashlib.sha256(crop.tobytes()).hexdigest())
    grid.save(a.out/'poses.png');whole.save(a.out/'arena.png')
    (a.out/'samples.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
