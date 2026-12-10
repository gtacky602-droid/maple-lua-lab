"""Exercise both Azhdaha absorption transitions from their live HP thresholds."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from PIL import Image,ImageDraw
from experience import LEVELS
from runtime import native,runtime
from test_weekly_composed_tiles import instrument,pixels
from tools.staged_weekly_test_support import staged_runtime

def arena(C,lua,pair):
    s=C.new(12);C.action(s,'story_start');C.grantExp(s,LEVELS[31]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor');C.action(s,'azhdaha_pair:'+pair)
    C.enterStoryNode(s,'azhdaha-dragon-seal-arena');w,spec=C.currentWeeklyBoss(s);s.actors[2].hp=0
    a=s.actors[1];a.x,a.y,a.ground,a.inv=490,480,True,0
    return s,w,spec

def fight(gil,patch,pair,measure,canvas=None):
    if patch:ctx,lua,tmp=instrument(gil,patch);C=ctx.C
    else:ctx,lua=staged_runtime(gil);C=ctx.C
    s,w,spec=arena(C,lua,pair);empty=lua.table();results=[]
    filter_draws=lua.eval("""function(f) local other={};local tiles=0;for _,d in ipairs(f.draws)do
      if d.source=='azhdaha-idle-source-v1.png' then tiles=tiles+1 else other[#other+1]=d end end
      return other,tiles end""")
    for phase in [1,2]:
        s.actors[1].hp=140  # Each forced threshold starts with the same surviving actor.
        w.primary.hp=990 if phase==1 else 490
        C.step(s,1/60,empty);assert w.cast.id=='WZ09'
        c=w.cast;semantic=sha256();worst=[0,0];minimum=640;hp=[];locks=[];windows=native(c.move.windows)
        for t in range(0,int(c.move.total)):
            if c.t<t:C.step(s,1/60,empty)
            assert c.t==t and w.cast and w.cast.id=='WZ09'
            f=C.frame(s,'sprite','h64c32')
            other,tiles=filter_draws(f)
            record=[t,w.form,c.infusion,c.origin,c.dir,c.floor,w.primary.hp,w.primary.invulnerable,s.actors[1].hp,native(other)]
            semantic.update(json.dumps(record,sort_keys=True,separators=(',',':')).encode())
            if not hp or hp[-1][1]!=s.actors[1].hp:hp.append([t,s.actors[1].hp])
            if t in native(c.move.locks):locks.append([t,c.origin,c.dir,c.floor])
            if measure:
                runs,width=ctx.fitForeground(f,5504);minimum=min(minimum,width)
                fixed=len(runs) if width==640 else len(ctx.raster(f,640,360))
                if fixed>worst[1]:worst=[t,fixed]
                if canvas and phase==1 and t in [60,90,348,430]:
                    col=[60,90,348,430].index(t)
                    screenshot=pixels(ctx.raster(f,640,360),640)
                    canvas.paste(screenshot.resize((320,180),Image.Resampling.NEAREST),(col*320,20))
                    ImageDraw.Draw(canvas).text((col*320+4,3),f'{c.infusion} / {t} / {width} / {fixed}')
            else: assert tiles==1
        results.append({'element':c.infusion,'ticks':int(c.move.total),'recover':c.move.recovery,
                        'windows':windows,'locks':locks,'hp':hp,'traceSHA256':semantic.hexdigest(),'worst640':worst,'minWidth':minimum})
        C.step(s,1/60,empty);assert w.cast is None
    return results

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('patch',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    res={};canvas=Image.new('RGB',(1280,200))
    for pair in ['pyro:electro','hydro:cryo']:
        original=fight(a.gil.resolve(),None,pair,False)
        candidate=fight(a.gil.resolve(),a.patch.resolve(),pair,True,canvas if pair=='pyro:electro' else None)
        assert [r['traceSHA256']for r in original]==[r['traceSHA256']for r in candidate]
        res[pair]=candidate;print(pair,[(r['minWidth'],r['worst640']) for r in candidate],flush=True)
    res['baselineGilSha256']=sha256(a.gil.read_bytes()).hexdigest()
    a.out.write_text(json.dumps(res,indent=2)+'\n',encoding='utf8');canvas.save(a.out.with_suffix('.png'))
