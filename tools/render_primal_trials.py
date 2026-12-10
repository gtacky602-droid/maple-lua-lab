"""Check the final fitted hazard against the same scene without it, and against an actor-free reference."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from audit_packed_roar import ROOT,load_engine
from experience import LEVELS
from test_weekly_composed_tiles import pixels

SCENE="""function(ctx,init,key,cuts,side,offset,t)
 local C=ctx.C
 local s,w,spec,a=init(cuts,'WG14',side)
 if key=='WG15' then
  while w.cast.key=='WG14' do a.inv=20;a.x=w.left+180;C.step(s,1/60,{}) end
 end
 assert(w.cast.key==key)
 while w.cast.t<t do a.inv=20;C.step(s,1/60,{}) end
 local b=s.actors[2]
 s.camera=0;a.x=side<0 and w.left+offset or spec.arena.right-offset
 b.x=side<0 and spec.arena.right-offset or w.left+offset
 a.y,b.y=480,480;b.hp=b.maxhp
 ctx.bind(s)
 local function split(f)
  local clean={};for k,v in pairs(f)do clean[k]=v end;clean.draws={}
  local z=f.weeklyBoss.primal.warnings[1];local count=0
  for _,d in ipairs(f.draws)do
   local edge=false
   if d.kind=='rect' and z then
    local x=d.x+s.camera
    local old=d.color=='#bd9aff' or d.color=='#f5eaff'
    local new=d.color=='#ffe394' or d.color=='#ff8d61'
    edge=(old or new) and (x==z.lo or x+d.w==z.hi) and d.y>=z.y-z.h-.01 and d.y<=z.y+4
   end
   if edge then count=count+1 else clean.draws[#clean.draws+1]=d end
  end
  return clean,count
 end
 local f=C.frame(s,'sprite','h64c32')
 local final,width=ctx.fit(f,5504)
 local clean,n=split(f)
 local reference=ctx.raster(clean,width,width*9//16)
 local x,y=a.x,b.x;a.x,b.x=-1000,-1200
 local bare=split(C.frame(s,'sprite','h64c32'))
 return final,width,reference,ctx.raster(bare,width,width*9//16),x,y,n
end"""
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path);p.add_argument('out',type=Path);p.add_argument('--overlay',type=Path)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    vm,ctx=load_engine(a.readback,a.overlay or a.readback)
    raw=(a.readback/'MapleView.lua').read_text(encoding='utf8')
    vm.execute(raw.split('local workshop,workshopIndex=nil,1')[0]+'ctx.fit=fitForeground;ctx.raster=raster;ctx.bind=function(v)s=v end\nend')(ctx)
    init,_=vm.execute((ROOT/'tools/audit_primal_trials.lua').read_bytes())(ctx.C,{},LEVELS[103]['maple_reference_total_exp_to_reach'])
    scene=vm.eval(SCENE)
    records=[];board=Image.new('RGB',(900,4*190),'#20212a');pen=ImageDraw.Draw(board)
    for i,(key,cuts) in enumerate([('WG14',0),('WG14',3),('WG15',0),('WG15',3)]):
        for j,t in enumerate(([224,300,306] if key=='WG14' else [0,180,192])):
            for side in [-1,1]:
                runs,w,ref,bare,x,y,count=scene(ctx,init,key,cuts,side,2,t)
                im=pixels(runs,w);clean=np.asarray(pixels(ref,w));bg=np.asarray(pixels(bare,w));pic=np.asarray(im)
                dif=(pic!=clean).any(axis=2);actors=[]
                for loc in [x,y]:
                    l,r=round((loc-22)*w/960),round((loc+22)*w/960)
                    top,bottom=round(395*w/960),round(480*w/960)
                    mask=(bg[top:bottom,l:r]!=clean[top:bottom,l:r]).any(axis=2)
                    actors.append([int(mask.sum()),int((mask&dif[top:bottom,l:r]).sum())])
                records.append({'card':key,'cuts':cuts,'tick':t,'side':side,'width':w,'runs':len(runs),'edges':count,'visibleEffectPixels':int(dif.sum()),'actorPixelsAndHidden':actors})
                if side<0:
                    board.paste(im.resize((300,169),Image.Resampling.NEAREST),(300*j,190*i+19))
                    pen.text((300*j+5,190*i+2),f'{key} cut {cuts} tick {t} / {w}px',fill='white')
    board.save(a.out/'foreground.png');(a.out/'foreground.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
