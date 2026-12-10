"""Render the shipped claw combo, low kicks and claw rush at both facings."""
import argparse, hashlib, json, tempfile, shutil
from pathlib import Path
import sys
from PIL import Image, ImageDraw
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
                rs,w=ctx.fitForeground(f,5504);rgb=pixels(rs,w).resize((960,540),Image.Resampling.NEAREST)
                cx=round(x+dir*32);crop=rgb.crop((cx-80,round(y)-130,cx+80,round(y)+4))
                grid.paste(crop,(j*160,i*154+20));d.text((j*160+2,i*154+2),f'{key} {"L" if dir<0 else "R"} t{t}',fill='white')
                whole.paste(rgb.resize((240,135),Image.Resampling.NEAREST),(j*240,i*155+20))
                wd.text((j*240+3,i*155+2),f'{key} {"L" if dir<0 else "R"} t{t}',fill='white')
                colors={'#ffa7ba','#bb475b'}
                ink=sum(n for n,color in pixels(rs,w).getcolors(w*w) if '#%02x%02x%02x'%color[:3] in colors)
                result[f'{key}/{dir}/{t}']=dict(width=w,runs=len(rs),bossX=x,direction=face,
                    visibleMarkPixels=ink,areas=native(f.endgameRun.areas),cropSHA256=hashlib.sha256(crop.tobytes()).hexdigest())
    grid.save(a.out/'poses.png');whole.save(a.out/'arena.png')
    (a.out/'samples.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
