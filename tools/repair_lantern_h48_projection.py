"""Repair projected protected cells by restoring both source-owner runs and their neighbours."""
from argparse import ArgumentParser
import json,gzip
from pathlib import Path
from audit_packed_roar import load_engine
from audit_chapter_h48_zoom import native_grid
from audit_chapter_h48_budget import ASSETS,FILES,PROFILE,protected,encode,pixels
from audit_boss_raster import runs,compare
from h48_run_cost import improve_runs
from scipy.ndimage import binary_dilation
from skimage.color import rgb2lab,deltaE_ciede2000
import numpy as np
p=ArgumentParser(description=__doc__)
p.add_argument('base',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
lua,ctx=load_engine(a.base,a.base)
raw=(a.base/'MapleView.lua').read_text(encoding='utf8').split('local workshop,workshopIndex=nil,1')[0]
anchor='local runs={}\nlocal previous={}\nlocal stride=width+1'
assert raw.count(anchor)==1
lua.execute(raw.replace(anchor,'if ctx.probeCells then return cells end\n'+anchor)+'ctx.raster=raster;s=ctx.C.new(8);s.platforms={};ctx.probeCells=true\nend')(ctx)
sample=lua.eval("""function(ctx,art,grid,x,y,h,w,flip,res)
 local old=art.profiles.h48c32;art.profiles.h48c32=grid
 local f={draws={}};ctx.C.drawFieldDisplayArt(f,art,x,y,h,'rect','h48c32',flip,nil,nil,nil,w)
 art.profiles.h48c32=old;return ctx.raster(f,res,res*9//16)
end""")
owners=lua.eval("""function(a,b,lock,left,right)
 local result={}
 for i,v in pairs(lock) do
  if v=='#ff00ff' and a[i]~=b[i] then
   result[#result+1]={left[i],right[i]}
  end
 end
 return result
end""")
out=json.loads(Path('evidence/chapter-h48-budget/lantern-halo2/lantern-h48.json').read_bytes())
stock=json.loads((ASSETS/FILES['lantern'][0]).read_bytes())
trace=json.loads(gzip.decompress(Path('evidence/chapter-ordered-storage/projection.json.gz').read_bytes()))
record={}
for pose in ['cracked','settled']:
 entry=stock['poses'][pose];art=ctx.C.lanternSheetArt[pose];base=entry['profile'][PROFILE]
 original=pixels(entry); ref=original[:,:,:3]; mask=original[:,:,3]>0
 locked=protected('lantern',pose,mask)
 fixed=mask & binary_dilation(locked,structure=np.ones((3,3)),iterations=2)
 colors=np.unique(ref[mask],axis=0)
 look={tuple(rgb):i+1 for i,rgb in enumerate(colors)}
 def indices(rgba):
  data=np.zeros(mask.shape,np.int16)
  data[mask]=[look[tuple(c)] for c in rgba[:,:,:3][mask]]
  return data
 stock_indices=indices(original)
 idx=indices(pixels(out['poses'][pose]))
 lab=rgb2lab(colors[None])[0]
 dist=np.zeros((len(colors)+1,len(colors)+1))
 dist[1:,1:]=deltaE_ciede2000(lab[:,None],lab[None,:])
 positions={(475.35,354.25,86*s,69*s,f,w) for s in (1.,1.4) for f in (False,True) for w in (624,640)}
 for scene,data in trace.items():
  if scene=='Canopy':continue
  for key in data['transforms']:
   n,x,y,h,flip,w=key.split('/')
   if n==pose:positions.add((float(x),float(y),float(h),float(w),flip=='true',640))
 def markers(grid):
  rs=runs(grid)
  return rs,native_grid(dict(width=grid['width'],height=grid['height'],runs=[[*r[:4],f'#{i+65536:06x}'] for i,r in enumerate(rs)]),lua)
 rs,marker=markers(base)
 mark=native_grid(encode(locked.astype('u1'),np.array([[255,0,255]],'u1')),lua)
 basegrid=native_grid(base,lua)
 refs={q:(sample(ctx,art,basegrid,*q),sample(ctx,art,mark,*q),sample(ctx,art,marker,*q)) for q in sorted(positions)}
 attempts=[]
 for iteration in range(6):
  candidate=encode(idx,colors);rs2,m2=markers(candidate);grid=native_grid(candidate,lua)
  patch=np.zeros_like(mask);bad=0;worst=0
  for q,(baseline,lock,first) in refs.items():
   mismatches=owners(baseline,sample(ctx,art,grid,*q),lock,first,sample(ctx,art,m2,*q))
   bad+=len(mismatches);worst=max(worst,len(mismatches))
   for pair in mismatches.values():
    for k,rows in [(1,rs),(2,rs2)]:
     value=pair[k]
     if not value:continue
     x,y,w,h,_=rows[int(value[1:],16)-65536]
     patch[y:y+h,x:x+w]=True
  attempts.append({'pass':iteration,'views':len(refs),'mismatchedSamples':bad,'worst':worst,'runs':len(rs2)})
  print(pose,attempts[-1],flush=True)
  if not bad:break
  fixed|=mask & binary_dilation(patch,structure=np.ones((3,3)),iterations=2+iteration)
  idx[fixed]=stock_indices[fixed]
  if len(runs(encode(idx,colors)))>1200:
   idx=improve_runs(stock_indices,stock_indices,idx,fixed,dist,16.,.047)
  assert np.array_equal(idx[fixed],stock_indices[fixed])
 else:raise AssertionError('unresolved protected pixels')
 out['poses'][pose]['profile'][PROFILE]=candidate
 metrics,_=compare(entry,out['poses'][pose],PROFILE)
 assert all(metrics['checks'].values()),metrics
 record[pose]={'iterations':attempts,'sourceComparison':metrics}
(a.output/'lantern-h48.json').write_text(json.dumps(out,separators=(',',':'))+'\n',encoding='utf8')
(a.output/'repairs.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf8')

