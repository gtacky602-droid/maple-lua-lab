"""Compare R502/R503 readback frames and HP on the same trial route."""
import argparse,json,sys,tempfile,shutil
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from test_weekly_composed_tiles import instrument,pixels
from experience import LEVELS

DRIVE="""function(ctx,key,need)
 local C=ctx.C
 local s=C.new(12)
 C.action(s,'story_start');C.grantExp(s,XP,'quest')
 C.enterStoryNode(s,'nod-town');C.action(s,'story_accept:stygian-rerir-commission')
 C.enterStoryNode(s,'nod-stygian-hunt');C.action(s,'stygian_start:rerir:normal:troupe')
 local r,a=s.endgameRun,s.actors[1]
 r.stage,r.rest,r.normals=2,0,r.spec.trials.normalBetween
 r.trials[1]=key=='RR09' and 'queued' or 'done'
 if key=='RR13' then r.trials[2]='queued' end
 a.x,a.y,a.vy,a.ground=480,480,0,true
 while not r.cast do C.step(s,1/60,{}) end
 local c=r.cast;assert(c.key==key)
 return function(t)
  while c.t<t do
   local p
   if c.t>=135 and c.collected<need then
    for _,u in ipairs(c.pickups) do if not u.owner then p=u;break end end
   end
   local dx=p and p.x-a.x or 0
   local jump=p and p.y<400 and math.abs(dx)<100
   if jump and a.ground and a.y>440 then C.action(s,'jump') end
   if p and p.y>400 and a.ground and a.y<450 then C.action(s,'drop') end
   C.step(s,1/60,{left=dx < -2,right=dx>2,jump=jump})
  end
  local f=C.frame(s,'sprite','h64c32')
  local count=0;local sequence={}
  for _,d in ipairs(f.draws) do
   if d.rerirMark then count=count+1 else
    sequence[#sequence+1]=table.concat({d.kind,d.x or 0,d.y or 0,d.w or 0,d.h or 0,d.color or '',d.opacity or 1,d.text or '',d.rotation or 0},'/')
   end
  end
  local mark=f.endgameRun.protectionMark
  local loc=mark and mark.places[1]
  return f,count,loc and loc[1],loc and loc[2],mark and mark.phase,a.hp,c.collected,table.concat(sequence,'|')
 end
end"""

def open_stage(path,temp):
    script=path.parent/'work'/path.stem/'work/readback/MapleView.lua'
    shutil.copyfile(script,temp/'MapleView.lua')
    ctx,lua,host=instrument(path,temp)
    lua.globals().XP=LEVELS[123]['maple_reference_total_exp_to_reach']
    return ctx,lua.eval(DRIVE),host

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old',type=Path);p.add_argument('new',type=Path);a=p.parse_args()
    out=ROOT/'evidence/rerir-three-light-mark';out.mkdir(exist_ok=True)
    data=[];photos=[]
    with tempfile.TemporaryDirectory() as t:
        old= open_stage(a.old,Path(t));new=open_stage(a.new,Path(t))
        for key in ['RR09','RR13']:
            for need in range(4):
                controls=[api(ctx,key,need) for ctx,api,_ in (old,new)]
                for tick in [119,204,287,356,366,960,1007,1008,1019,1020]:
                    before,after=[cb(tick) for cb in controls]
                    f,n,x,y,phase,hp,col,sequence=after
                    assert before[5:]==after[5:],(key,need,tick,'unmarked draws or HP')
                    assert before[1]==0 and n==(14 if col==3 and tick<1020 else 0)
                    if tick>=960:assert col==need,(key,need,col)
                    if tick==1008:assert hp==(140 if col==3 else 84)
                    item=dict(card=key,requested=need,tick=tick,collected=col,hp=hp,rects=n)
                    if n or tick in (1008,1020):
                        runs,w=new[0].fitForeground(f,5504)
                        oldruns,oldw=old[0].fitForeground(before[0],5504)
                        item.update(width=w,runs=len(runs),beforeWidth=oldw,beforeRuns=len(oldruns),runDelta=len(runs)-len(oldruns))
                        assert w==oldw
                        assert len(runs)<=5504
                        if n:
                            img=pixels(runs,w)
                            crop=img.crop((round(x*w/960),round(y*w/960),round((x+32)*w/960),round((y+32)*w/960)))
                            rgb=np.array(crop);color=(255,241,174) if phase==0 else (255,253,224)
                            item.update(x=x,y=y,phase=phase,litPixels=int(np.all(rgb==color,axis=2).sum()))
                            assert item['litPixels']>0,(key,tick,item)
                            if key=='RR09' and tick in (356,366,1008,1019):
                                photos.append((str(tick),img.crop((max(0,round((x-60)*w/960)),max(0,round((y-8)*w/960)),round((x+94)*w/960),round((y+155)*w/960))).resize((194,204),Image.Resampling.NEAREST)))
                    data.append(item)
    canv=Image.new('RGB',(max(1,len(photos))*194,234),'#202935');pen=ImageDraw.Draw(canv)
    for i,(tag,im) in enumerate(photos):
        canv.paste(im,(i*194,28));pen.text((i*194+8,7),'RR09 t='+tag,fill='white')
    canv.save(out/'native.png');(out/'native.json').write_text(json.dumps(data,indent=2)+'\n','utf8')
    print('packed cases',len(data),'lit samples',len([d for d in data if d.get('litPixels')]))
if __name__=='__main__':main()

