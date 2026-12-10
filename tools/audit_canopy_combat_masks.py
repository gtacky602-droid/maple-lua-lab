"""Trace real six-pose transform calls and compare all distinct projected locked masks."""
import argparse,json
from pathlib import Path
from audit_packed_roar import load_engine
from audit_chapter_h48_budget import ASSETS,FILES,PROFILE,encode,protected,pixels
from audit_chapter_h48_zoom import native_grid
from audit_canopy_standard_cost import SIM
from runtime import native
import numpy as np

def main():
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('fixture',type=Path)
    p.add_argument('candidate',type=Path);p.add_argument('out',type=Path);args=p.parse_args()
    lua,ctx=load_engine(args.base,args.base)
    src=(args.base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
    tag='local runs={}\nlocal previous={}\nlocal stride=width+1'
    assert src.count(tag)==1
    lua.execute(src.replace(tag,'if ctx.probeCells then return cells end\n'+tag)+
                'ctx.raster=raster;ctx.bindState=function(st)s=st end\nend')(ctx)
    fixture=next(l for l in args.fixture.read_text(encoding='utf8').splitlines() if l.startswith('local rectAuditCases='))
    item=lua.execute('return '+fixture.split('=',1)[1])[1]
    src=SIM.split(' local poseNames={}')[0]
    src+= """ local C=ctx.C;local names={};for n,a in pairs(C.canopySheetArt) do names[a]=n end
 local call=C.drawFieldDisplayArt;local pos={};local ticks={}
 C.drawFieldDisplayArt=function(f,art,x,y,h,m,p,flip,...)
  if names[art] then
   local id=string.format('%s/%.10f/%.10f/%.10f/%s',names[art],x,y,h,tostring(flip))
   pos[id]={pose=names[art],x=x,y=y,h=h,flip=flip}
   ticks[#ticks+1]=id
  end
  return call(f,art,x,y,h,m,p,flip,...)
 end
 for t=1,limit do C.frame(s,'sprite','h64c32');C.step(s,1/60,{}) end
 C.drawFieldDisplayArt=call;s.platforms={};ctx.probeCells=true
 return pos,ticks
end"""
    poses,ticks=lua.eval(src)(ctx,item,1100)
    metadata=json.loads((ASSETS/FILES['canopy'][1]).read_bytes())
    art=json.loads(args.candidate.read_bytes())
    from base64 import b64decode
    import zlib
    def profile(row):
        raw=zlib.decompress(b64decode(row['data']),wbits=-15)
        return lua.table_from(dict(width=row['width'],height=row['height'],runs=[
            [x,y,w+1,h+1,'#'+bytes([r,g,b]).hex()] for x,y,w,h,r,g,b in zip(*[iter(raw)]*7)]),recursive=True)
    grids={n:profile(r) for n,r in art.items()}
    marks={n:native_grid(encode(protected('canopy',n,pixels(a)[:,:,3]>0).astype(np.uint8),np.array([[255,0,255]],np.uint8)),lua)
           for n,a in metadata['poses'].items()}
    measure=lua.eval("""function(ctx,q,cand,mark)
 local C=ctx.C;local art=C.canopySheetArt[q.pose];local saved=art.profiles.h48c32
 local function sample(g)
  art.profiles.h48c32=g;local f={draws={}}
  C.drawFieldDisplayArt(f,art,q.x,q.y,q.h,'rect','h48c32',q.flip,nil,nil,nil,159)
  return ctx.raster(f,640,360)
 end
 local ref,pic,locked=sample(saved),sample(cand),sample(mark);art.profiles.h48c32=saved
 local diff,mask=0,0
 for i,v in pairs(locked) do if v=='#ff00ff' and ref[i]~=pic[i] then diff=diff+1 end end
 for i in pairs(ref) do if not pic[i] then mask=mask+1 end end
 for i in pairs(pic) do if not ref[i] then mask=mask+1 end end
 return diff,mask
end""")
    samples={}
    for key,q in poses.items():
        d,m=measure(ctx,q,grids[q.pose],marks[q.pose]);samples[key]=dict(locked=d,silhouette=m)
    keys=native(ticks)
    stats=dict(frames=len(keys),distinct=len(samples),framesWithProtectedError=sum(samples[k]['locked']>0 for k in keys),
               worstProtected=max(v['locked'] for v in samples.values()),worstSilhouette=max(v['silhouette'] for v in samples.values()))
    args.out.write_text(json.dumps(dict(summary=stats,transforms=samples,ticks=keys),separators=(',',':')),encoding='utf8')
    print(stats)

if __name__=='__main__':main()
