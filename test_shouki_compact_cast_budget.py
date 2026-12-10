import argparse
import json
from hashlib import sha256
from pathlib import Path
from PIL import Image, ImageDraw
from runtime import native
from experience import LEVELS
from test_weekly_composed_tiles import instrument,pixels


def setup(ctx,lua,move,actor_x=300):
    C=ctx.C;s=C.new(12);C.action(s,'story_start')
    C.grantExp(s,LEVELS[63]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'sumeru-hub');C.enterStoryNode(s,'shouki-godmaking-arena')
    w,spec=C.currentWeeklyBoss(s)
    s.actors[2].hp=0
    a=s.actors[1];a.x,a.y,a.ground,a.inv=actor_x,480,True,0
    w.index=list(spec.orders[1].values()).index(move)+1;w.rest=0
    C.step(s,1/60,lua.table())
    assert w.cast.id==move
    return s,w,spec


def profile(gil,folders,out,actor_x):
    report={};canvas=Image.new('RGB',(1280,len(folders)*192))
    for i,pair in enumerate(folders):
        label,path=pair.split('=',1)
        report[label]={}
        for move in ('WN01','WN02'):
            ctx,lua,tmp=instrument(gil,Path(path).resolve())
            C=ctx.C;s,w,spec=setup(ctx,lua,move,actor_x)
            c=w.cast;empty=lua.table();worst={'count':0};minwidth=640;trace=sha256();hp=[];sample=[]
            for t in range(1,int(c.move.total)):
                while c.t<t:C.step(s,1/60,empty)
                f=C.frame(s,'sprite','h64c32')
                runs,width=ctx.fitForeground(f,5504);minwidth=min(width,minwidth)
                n=len(runs) if width==640 else len(ctx.raster(f,640,360))
                if n>worst['count']:worst={'tick':t,'count':n,'headroom':5504-n}
                if not hp or hp[-1][1]!=s.actors[1].hp:hp.append([t,s.actors[1].hp])
                a=f.weeklyBoss.giantArms
                markers=[]
                if a:
                    for j in range(1,len(a)+1):
                        arm=a[j]
                        markers.append([arm[k] for k in ['side','index','x','y','width','height','shoulderX','shoulderY']])
                trace.update(json.dumps([t,s.actors[1].hp,w.primary.hp,spec.floorY,markers]).encode())
                if (move,t) in [('WN01',75),('WN01',90),('WN02',120),('WN02',168)]:
                    col=[('WN01',75),('WN01',90),('WN02',120),('WN02',168)].index((move,t))
                    img=pixels(ctx.raster(f,640,360),640)
                    canvas.paste(img.resize((320,180),Image.Resampling.NEAREST),(col*320,192*i+12))
                    ImageDraw.Draw(canvas).text((col*320+4,192*i),f'{label} / {move} {t} / width {width}')
                    sample.append([t,n,width])
            report[label][move]={'frames':t,'minWidth':minwidth,'worst640':worst,'hp':hp,'jointHpSha256':trace.hexdigest(),'samples':sample}
            print(label,move,t,minwidth,worst,flush=True)
    for key in report:
        for move in ('WN01','WN02'):
            assert report[key][move]['jointHpSha256']==report[next(iter(report))][move]['jointHpSha256']
    out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8');canvas.save(out.with_suffix('.png'))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('out',type=Path);p.add_argument('folders',nargs='+')
    p.add_argument('--actor-x',type=int,default=300)
    a=p.parse_args();profile(a.gil.resolve(),a.folders,a.out,a.actor_x)
