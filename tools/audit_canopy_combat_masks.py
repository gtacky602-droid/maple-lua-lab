"""Trace real six-pose transform calls and compare all distinct projected locked masks."""
import argparse,json
from pathlib import Path
from PIL import Image, ImageDraw
from audit_packed_roar import load_engine
from audit_chapter_h48_budget import ASSETS,FILES,PROFILE,encode,protected,pixels
from audit_chapter_h48_zoom import native_grid
from audit_canopy_standard_cost import SIM

import numpy as np

def main():
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('fixture',type=Path)
    p.add_argument('candidate',type=Path);p.add_argument('out',type=Path);
    p.add_argument('--case',choices=['Canopy','LanternShell','LanternFinal','LanternClose'],default='Canopy')
    p.add_argument('--preview', type=Path, help='Save the two worst differing transforms at native pixel scale.')
    args=p.parse_args()
    boss='canopy' if args.case=='Canopy' else 'lantern'
    lua,ctx=load_engine(args.base,args.base)
    src=(args.base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    tag='local runs={}\nlocal previous={}\nlocal stride=width+1'
    assert src.count(tag)==1
    lua.execute(src.replace(tag,'if ctx.probeCells then return cells end\n'+tag)+
                'ctx.raster=raster;ctx.bindState=function(st)s=st end\nend')(ctx)
    fixture=next(l for l in args.fixture.read_text(encoding='utf8').splitlines() if l.startswith('local rectAuditCases='))
    item=next(v for v in lua.execute('return '+fixture.split('=',1)[1]).values() if v.id==('LanternShell' if args.case=='LanternClose' else args.case))
    item.approach=args.case=='LanternClose'
    src=SIM.split(' local poseNames={}')[0]
    src+= """ local C=ctx.C;local names={};for n,a in pairs(item.id=='Canopy' and C.canopySheetArt or C.lanternSheetArt) do names[a]=n end
 local call=C.drawFieldDisplayArt;local pos={};local ticks={};local tick=0
 C.drawFieldDisplayArt=function(f,art,x,y,h,m,p,flip,...)
  if names[art] then
   local id=string.format('%s/%.10f/%.10f/%.10f/%s',names[art],x,y,h,tostring(flip))
   local width=select(4,...)
   if item.id~='Canopy' then id=id..'/'..tostring(width) end
   pos[id]={pose=names[art],x=x,y=y,h=h,flip=flip,width=width}
   ticks[tick][#ticks[tick]+1]=id
  end
  return call(f,art,x,y,h,m,p,flip,...)
 end
 for t=1,limit do tick=t;ticks[t]={};C.frame(s,'sprite','h64c32');C.step(s,1/60,{}) end
 C.drawFieldDisplayArt=call;s.platforms={};ctx.probeCells=true
 return pos,ticks
end"""
    poses,ticks=lua.eval(src)(ctx,item,1100)
    metadata=json.loads((ASSETS/FILES[boss][1]).read_bytes())
    art=json.loads(args.candidate.read_bytes())
    from base64 import b64decode
    import zlib
    def profile(row):
        raw=zlib.decompress(b64decode(row['data']),wbits=-15)
        return lua.table_from(dict(width=row['width'],height=row['height'],runs=[
            [x,y,w+1,h+1,'#'+bytes([r,g,b]).hex()] for x,y,w,h,r,g,b in zip(*[iter(raw)]*7)]),recursive=True)
    if boss=='canopy': grids={n:profile(r) for n,r in art.items()}
    else: grids={n:native_grid(v['profile'][PROFILE],lua) for n,v in art['poses'].items()}
    marks={n:native_grid(encode(protected(boss,n,pixels(a)[:,:,3]>0).astype(np.uint8),np.array([[255,0,255]],np.uint8)),lua)
           for n,a in metadata['poses'].items()}
    measure=lua.eval("""function(ctx,q,cand,mark,boss,capture)
 local C=ctx.C;local art=(boss=='canopy' and C.canopySheetArt or C.lanternSheetArt)[q.pose];local saved=art.profiles.h48c32
 local function sample(g)
  art.profiles.h48c32=g;local f={draws={}}
  C.drawFieldDisplayArt(f,art,q.x,q.y,q.h,'rect','h48c32',q.flip,nil,nil,nil,q.width)
  return ctx.raster(f,640,360)
 end
 local ref,pic,locked=sample(saved),sample(cand),sample(mark);art.profiles.h48c32=saved
 local diff,mask=0,0
 for i,v in pairs(locked) do if v=='#ff00ff' and ref[i]~=pic[i] then diff=diff+1 end end
 for i in pairs(ref) do if not pic[i] then mask=mask+1 end end
 for i in pairs(pic) do if not ref[i] then mask=mask+1 end end
 if capture then return ref,pic,locked end
 return diff,mask
end""")
    samples={}
    for key,q in poses.items():
        d,m=measure(ctx,q,grids[q.pose],marks[q.pose],boss);samples[key]=dict(locked=d,silhouette=m)
    groups=[list(t.values()) for t in ticks.values()]
    keys=[k for group in groups for k in group] if boss=='canopy' else groups
    stats=dict(frames=len(groups),bodySamples=sum(map(len,groups)),distinct=len(samples),framesWithProtectedError=sum(any(samples[k]['locked']>0 for k in group) for group in groups),
               worstProtected=max(v['locked'] for v in samples.values()),worstSilhouette=max(v['silhouette'] for v in samples.values()))
    if args.preview:
        bad=sorted((k for k in samples if samples[k]['locked']),key=lambda k:-samples[k]['locked'])[:2]
        if not bad: raise ValueError('No protected-pixel differences to preview')
        board=Image.new('RGB',(540,220*len(bad)),'#242635')
        pen=ImageDraw.Draw(board)
        for row,k in enumerate(bad):
            q=poses[k]
            ref,pic,locked=measure(ctx,q,grids[q.pose],marks[q.pose],boss,True)
            ref,pic,locked=dict(ref.items()),dict(pic.items()),dict(locked.items())
            delta={i:'#ff348a' for i in locked if locked[i]=='#ff00ff' and ref.get(i)!=pic.get(i)}
            bbox=(round(q.x*2/3)-45,round(q.y*2/3)-95)
            for col,cells in enumerate((ref,pic,{**pic,**delta})):
                image=Image.new('RGB',(90,100),'#343947')
                for i,color in cells.items():
                    x,y=i%640-bbox[0],i//640-bbox[1]
                    if 0<=x<90 and 0<=y<100 and isinstance(color,str):
                        image.putpixel((x,y),tuple(bytes.fromhex(color[1:7])))
                board.paste(image.resize((180,200),Image.Resampling.NEAREST),(col*180,row*220+18))
            tick=next(i for i,g in enumerate(groups) if k in g)
            pen.text((3,row*220+2),f'tick {tick}   shipped / halo2 / protected changes (pink)',fill='white')
        board.save(args.preview)
    args.out.write_text(json.dumps(dict(summary=stats,transforms=samples,ticks=keys),separators=(',',':')),encoding='utf8')
    print(stats)

if __name__=='__main__':main()
