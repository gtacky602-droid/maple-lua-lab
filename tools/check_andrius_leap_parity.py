"""Check that the other wolf moves keep every ordered rectangle, projectile and hit after the WA03 change."""
import argparse,hashlib,json
from pathlib import Path
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_leap_geometry import OUT

MOVES=('WA01','WA02','WA04','WA05','WA07','WA08','WA09','WA10','WA11')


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
    for key in MOVES:
        for side in (-1,1):
            s,w,a=setup(C,vm,480,side,480+side*100,key)
            if key in ('WA07','WA08','WA09','WA10','WA11'):w.stage,w.awakened='P2',True
            digest=hashlib.sha256();hit=[];stop=w.cast.total
            for t in range(1,stop+1):
                old=a.hp;C.step(s,1/60,vm.table());digest.update(frame(C,s,w).encode()+b'\n')
                if a.hp!=old:hit.append([t,old,a.hp])
            result[f'{key}/{side}']=dict(frames=stop,hits=hit,sha256=digest.hexdigest())
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):p.add_argument(k,type=Path)
    a=p.parse_args();old,new=sample(a.before),sample(a.after)
    assert old==new
    (OUT/'related-moves.json').write_text(json.dumps(dict(frames=sum(v['frames'] for v in new.values()),moves=new),indent=2)+'\n','utf8')
    print(len(new),'casts',sum(v['frames'] for v in new.values()),'frames identical')
