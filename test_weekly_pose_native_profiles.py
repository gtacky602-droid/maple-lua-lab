"""Measure the same moves on R452 and the R453 pose candidates at the view boundary."""
import argparse
import json
import tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from test_weekly_composed_tiles import instrument,pixels,setup_boss

def test(gil,directory,boss,move,ticks):
    ctx,lua,tmp=instrument(gil,directory)
    C=ctx.C;s,w=setup_boss(C,lua,boss,move)
    out=[]
    for t in ticks:
        while w.cast.tick<t:C.step(s,1/60,lua.table())
        f=C.frame(s,'sprite','h64c32')
        fixed=ctx.raster(f,640,360)
        fitted,width=ctx.fitForeground(f,5504)
        out.append(({'tick':t,'hp':s.actors[1].hp,'width':width,'count':len(fitted),'full640':len(fixed),
                     'headroom':5504-len(fitted)},pixels(fixed,640),pixels(fitted,width).resize((640,360),Image.Resampling.NEAREST)))
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('baseline',type=Path);p.add_argument('motion',type=Path);p.add_argument('patched',type=Path);p.add_argument('out',type=Path);p.add_argument('--selected',type=Path)
    a=p.parse_args();results={}
    ticksByBoss={'andrius':('WA10',[96,108,138,168]),'dvalin':('WD03',[75,90,130,180])}
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        base=root/'baseline';base.mkdir()
        view=a.baseline.parent/'work'/a.baseline.stem/'work/readback/MapleView.lua'
        (base/'MapleView.lua').write_bytes(view.read_bytes())
        variants=[('R452',a.baseline,base),('full',a.motion,a.patched)]
        preferred="if mode~='rect' and not art.profiles[profile] then profile="
        source=(a.patched/'MapleLogic005.lua').read_text(encoding='utf8')
        for name,n in [('light',0),('light-coarse',2)]:
            trial=root/name;trial.mkdir()
            code=source.replace(preferred,"if mode~='rect' and (art.source:find('andrius%-weekly') or art.source:find('dvalin%-weekly')) then profile='h32c16'"+(' ;columns=2' if n else '')+" end\n  "+preferred)
            assert code!=source
            (trial/'MapleLogic005.lua').write_text(code,encoding='utf8')
            (trial/'MapleView.lua').write_bytes((a.patched/'MapleView.lua').read_bytes())
            variants.append((name,a.motion,trial))
        trial=root/'light-parts';trial.mkdir()
        (trial/'MapleLogic005.lua').write_bytes((root/'light'/'MapleLogic005.lua').read_bytes())
        view=(a.patched/'MapleView.lua').read_text(encoding='utf8')
        anchor='if obj then local p=animated(obj,obj.profiles.h64c32 or obj.profiles.h48c32 or obj.profiles.h32c16 or obj.profiles.legacy)'
        assert view.count(anchor)==1
        view=view.replace(anchor,anchor+"\nif f.weeklyBoss and f.weeklyBoss.move=='WD03' and obj.source=='dvalin-weekly-parts-source-v1.png' then p=obj.profiles.h32c16 or p end")
        (trial/'MapleView.lua').write_text(view,encoding='utf8')
        variants.append(('light-parts',a.motion,trial))
        if a.selected: variants.append(('protected',a.motion,a.selected))
        canvas=Image.new('RGB',(len(variants)*360,2*226))
        for boss,(move,ticks) in ticksByBoss.items():
            before=None;full=None
            for column,(name,gil,path) in enumerate(variants):
                rows=test(gil.resolve(),path.resolve(),boss,move,ticks)
                if name=='R452':before=rows
                if name=='full':full=rows
                for i,(r,im,fit) in enumerate(rows):
                    assert r['hp']==before[i][0]['hp']
                    if full:
                        rgb=np.asarray(im).astype('int16')
                        ref=np.asarray(full[i][1]).astype('int16')
                        diff=np.max(np.abs(rgb-ref),axis=2)
                        r['changedPixelsVsFull']=int((diff>0).sum())
                        r['pixelsWithRGBErrorOver32']=int((diff>32).sum())
                    if i==1:
                        y=0 if boss=='andrius' else 226;x=column*360
                        canvas.paste(fit.resize((360,203),Image.Resampling.NEAREST),(x,y+22))
                        ImageDraw.Draw(canvas).text((x+4,y+3),f"{move} / {name} / {r['width']} / {r['count']}")
                results.setdefault(move,{})[name]=[r for r,_,_ in rows]
            print(move,{n:[(r['width'],r['count'],r['full640']) for r in rr] for n,rr in results[move].items()},flush=True)
        a.out.write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')
        canvas.save(a.out.with_suffix('.png'))
