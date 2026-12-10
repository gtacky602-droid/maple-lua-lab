"""Check the unchanged WA04 renderer and WA08 projectile trajectory after sharing helpers."""
import argparse,hashlib,json
from pathlib import Path
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_wave_geometry import OUT

def sample(gil):
    vm,C,_=runtime(gil)
    frame=vm.eval("""function(C,s,w)
      local f=C.frame(s,'sprite','h64c32');local out={}
      for _,d in ipairs(f.draws)do
       if d.kind=='rect' then out[#out+1]=table.concat({d.x,d.y,d.w,d.h,d.color,d.opacity or 1,d.rotation or 0},',') end
      end
      for _,p in pairs(w.cast and w.cast.bolts or {}) do out[#out+1]=table.concat({p.x,p.y,p.radius},',') end
      return table.concat(out,'|')
    end""")
    result={}
    for key in ('WA04','WA08'):
        for side in (-1,1):
            s,w,a=setup(C,vm,480,side,480+side*100,key)
            digest=hashlib.sha256();hit=[];stop=w.cast.total
            for t in range(1,stop+1):
                old=a.hp;C.step(s,1/60,vm.table());digest.update(frame(C,s,w).encode()+b'\n')
                if a.hp!=old:hit.append([t,old,a.hp])
            result[f'{key}/{side}']=dict(frames=stop,hits=hit,sha256=digest.hexdigest())
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):p.add_argument(k,type=Path)
    a=p.parse_args();old,new=sample(a.before),sample(a.after);assert old==new
    (OUT/'related-moves.json').write_text(json.dumps(new,indent=2)+'\n','utf8')
