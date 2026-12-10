"""Compare the old and moving WZ09 foreground at identical locked combat ticks."""
import argparse
import json
import tempfile
from pathlib import Path
from PIL import Image,ImageDraw
from test_weekly_composed_tiles import instrument,pixels
from test_azhdaha_absorption_motion import arena

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('gil',type=Path);p.add_argument('patch',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    canvas=Image.new('RGB',(1280,2*204));data={}
    with tempfile.TemporaryDirectory() as temp:
        baseline=Path(temp);(baseline/'MapleView.lua').write_bytes((a.gil.parent/'work'/a.gil.stem/'work/readback/MapleView.lua').read_bytes())
        for i,(label,source) in enumerate([('R459',baseline),('WZ09 candidate',a.patch)]):
            ctx,lua,tmp=instrument(a.gil.resolve(),source.resolve());s,w,_=arena(ctx.C,lua,'pyro:electro');w.primary.hp=990;empty=lua.table()
            data[label]=[]
            for t in range(397):
                ctx.C.step(s,1/60,empty)
                if t not in (75,90,348,396):continue
                f=ctx.C.frame(s,'sprite','h64c32');result,width=ctx.fitForeground(f,5504);raw=ctx.raster(f,640,360)
                pos=len(data[label])*320
                im=pixels(result,width).resize((320,180),Image.Resampling.NEAREST)
                canvas.paste(im,(pos,204*i+20));ImageDraw.Draw(canvas).text((pos+3,204*i+3),f'{label} / {t} / {width}px')
                data[label].append([t,width,len(result),len(raw)])
    a.out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8');canvas.save(a.out.with_suffix('.png'))
