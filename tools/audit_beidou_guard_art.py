"""Compare received branch, displayed area, actual HP and sampled final compositing."""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
from PIL import ImageChops
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audit_surveyor_parts import native_image,web_image
from audit_packed_roar import load_engine
from runtime import native,runtime
from experience import LEVELS

def main():
 p=argparse.ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--packed',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 if a.packed:
  vm,ctx=load_engine(a.packed,a.packed);c=ctx.C;v=(a.packed/'MapleView.lua').read_text(encoding='utf8');m='local workshop,workshopIndex=nil,1';assert v.count(m)==1
  vm.execute(v.split(m)[0]+'ctx.bind=function(v)s=v end;ctx.fit=fitForeground;ctx.raster=raster;ctx.cold=function() lastWidth,lastBudget,probeIn=640,0,0 end\nend')(ctx)
 else:vm,c=runtime();ctx=None
 exp=vm.table_from({k:LEVELS[lv-1]['maple_reference_total_exp_to_reach'] for k,lv in [('normal',30),('hard',58),('extreme',165)]})
 helper=vm.execute(Path(__file__).with_name('audit_beidou_duel.lua').read_bytes())(c,exp)
 select=vm.eval("""function(f,remove)
  local a={};local box=nil
  for i=#f.draws,1,-1 do local d=f.draws[i]
   if d.kind=='rect' and (d.color=='#ffe291' or d.color=='#ffab36' or d.color=='#dca7ff' or d.color=='#994cd2') then
    a[#a+1]={d.x,d.y,d.w,d.h,d.color}
    if remove then table.remove(f.draws,i) end
   end
  end
  return a
 end""")
 rows=[]; art=[]; samples=[]; empty=vm.table()
 for mode in ['normal','hard','extreme']:
  for key in ['quiet','baited','overhead','sweep']:
   for side in [-1,1]:
    for edge in [False,True]:
     s,r,b,h=helper.start(mode,key,side,edge,False)
     if ctx:ctx.bind(s)
     m=b.move
     for step in range(240):
      if b.move is None or b.move.key!=key:break
      tick=b.tick;phase=b.phase;f=c.frame(s,'sprite','h48c32');pieces=native(select(f,False))
      rows.append([mode,key,side,edge,step,phase,tick,b.span,b.x,b.dir,h.x,h.y,h.hp,b.hp,m.lo,m.hi,m.ground,m.height])
      art.append([mode,key,side,edge,step,phase,tick,b.dir,pieces])
      if mode=='hard' and key in ['quiet','baited'] and not edge and ((phase=='tell' and tick in [0,8,23,39,47,48]) or (phase=='strike' and tick in [7,8])):
       frame=f if ctx else c.frame(s,'rect','h48c32');width=960;cost=len(frame.draws)
       if ctx:ctx.cold();runs,width=ctx.fit(frame,5504);before=native_image(runs,width);cost=len(runs)
       else:before=web_image(frame)
       select(frame,True)
       without=native_image(ctx.raster(frame,width,width*9//16),width) if ctx else web_image(frame)
       diff=sum(ImageChops.difference(before,without).convert('L').histogram()[1:])
       image=f'{key}-{side}-{phase}-{tick}.png';x=int(b.x-s.camera);before.crop((x-125,286,x+125,485)).save(a.out/image)
       samples.append([key,side,phase,tick,len(pieces),diff,width,cost,image])
      c.step(s,1/60,empty)
 for name,data in [('combat',rows),('effect',art)]:
  raw=json.dumps(data,separators=(',',':'),sort_keys=True).encode()
  (a.out/(name+'.json.gz')).write_bytes(gzip.compress(raw,mtime=0))
  if name=='combat':digest=hashlib.sha256(raw).hexdigest()
 (a.out/'summary.json').write_text(json.dumps(dict(frames=len(rows),sha256=digest,samples=samples),indent=2),encoding='utf8')
if __name__=='__main__':main()

