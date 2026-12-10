"""Ensure the existing shared WA05 painter keeps its ordered commands and contacts."""
import argparse,hashlib,json
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_swipe_geometry import OUT

def trace(gil):
    vm,C,_=runtime(gil)
    sample=vm.eval("""function(C,s)
     local frame=C.frame(s,'sprite','h64c32');local rows={}
     for _,d in ipairs(frame.draws) do
      if d.color=='#85e5ff' or d.color=='#ffe5bf' then
       rows[#rows+1]=table.concat({d.kind,d.x,d.y,d.w,d.h,d.color,d.opacity or 1},':')
      end
     end
     return table.concat(rows,'|')
    end""")
    rows={}
    for side in (-1,1):
        s,w,a=setup(C,vm,480,side,480+side*80)
        frames=[]
        for tick in range(1,193):
            C.step(s,1/60,vm.table())
            frames.append((a.hp,sample(C,s)))
        rows[str(side)]=frames
    return rows

if __name__=='__main__':
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('before','after'):p.add_argument(n,type=Path)
    a=p.parse_args();old,new=trace(a.before),trace(a.after)
    assert old==new
    (OUT/'spin-parity.json').write_text(json.dumps({'frames':384,'orderedCueAndHPHash':hashlib.sha256(json.dumps(new).encode()).hexdigest()},indent=2)+'\n','utf8')
