"""Render locked cues on top of the final packed field and compare both actors with a no-cue reference."""
import argparse,json,shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from PIL import Image,ImageDraw
from audit_beidou_geometry import ROOT,LEVELS
from test_weekly_composed_tiles import instrument,pixels

def render(stage,out):
    out.mkdir(parents=True,exist_ok=True)
    base=stage.parent/'work'/stage.stem/'work/readback'
    canvas=Image.new('RGB',(900,170*5))
    results={}
    with TemporaryDirectory() as tmp:
        shutil.copyfile(base/'MapleView.lua',Path(tmp)/'MapleView.lua')
        ctx,lua,host=instrument(stage,Path(tmp))
        helper=lua.execute((ROOT/'tools/audit_beidou_duel.lua').read_bytes())(ctx.C,lua.table_from({'extreme':LEVELS[164]['maple_reference_total_exp_to_reach']}))
        extract=lua.execute((ROOT/'tools/beidou_effect_rects.lua').read_bytes())
        scene=lua.eval("""function(ctx,extract,s,b,a,phase,tick)
          while b.phase~=phase or b.tick~=tick do ctx.C.step(s,1/60,{}) end
          local m=b.move
          a.x,a.y=m.lo+2,480
          s.actors[2].x,s.actors[2].y=m.hi-2,480
          local f=ctx.C.frame(s,'sprite','h64c32')
          local runs,width=ctx.fitForeground(f,5504)
          local control={};for k,v in pairs(f) do control[k]=v end
          control.draws={};local rm={};for _,i in ipairs(extract(f,b,s.camera)) do rm[i]=true end
          for i,d in ipairs(f.draws) do if not rm[i] then table.insert(control.draws,d) end end
          local ax,bx=a.x,s.actors[2].x
          a.x,s.actors[2].x=-1000,-1200
          local bare=ctx.C.frame(s,'sprite','h64c32')
          local idx={};for _,i in ipairs(extract(bare,b,s.camera)) do idx[i]=true end
          local cmds={};for i,d in ipairs(bare.draws) do if not idx[i] then cmds[#cmds+1]=d end end
          bare.draws=cmds
          a.x,s.actors[2].x=ax,bx
          return runs,width,ctx.raster(control,width,width*9//16),ax-s.camera,bx-s.camera,ctx.raster(bare,width,width*9//16)
        end""")
        for i,key in enumerate(['baited','quiet','overhead','sweep','wakeBait']):
            s,r,b,a=helper.start('extreme',key,1,False,True)
            for j,(phase,tick) in enumerate([('tell',0),('strike',7),('strike',13)]):
                runs,w,ref,x,ally,bare=scene(ctx,extract,s,b,a,phase,tick)
                image=pixels(runs,w)
                before=np.asarray(pixels(ref,w))
                actual=np.asarray(image)
                dif=(before!=actual).any(axis=2)
                subjects=[]; scenery=np.asarray(pixels(bare,w))
                for loc in (x,ally):
                    l,h=round((loc-12)*w/960),round((loc+12)*w/960)
                    top,bot=round(405*w/960),round(476*w/960)
                    roi=before[top:bot,l:h]
                    visible=(roi!=scenery[top:bot,l:h]).any(axis=2)
                    subjects.append([int(visible.sum()),int((visible & dif[top:bot,l:h]).sum())])
                results[f'{key}/{phase}/{tick}']={'width':w,'runs':len(runs),'changedImagePixels':int(dif.sum()),'actorSpriteCorePixelsAndHidden':subjects}
                canvas.paste(image.resize((300,150),Image.Resampling.NEAREST),(j*300,i*170+20))
                ImageDraw.Draw(canvas).text((j*300+2,i*170+2),f'{key} {phase} {tick} / {w}px',fill='white')
    canvas.save(out/'foreground.png')
    (out/'foreground.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();render(args.stage,args.out)
