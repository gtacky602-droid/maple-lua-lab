"""Measure cold profile initialization in fresh packed Lua VMs and hash every ordered tuple."""
import argparse, hashlib, json
from pathlib import Path
from audit_packed_roar import load_engine

SAMPLE="""function(ctx)
 collectgarbage('collect')
 local before=collectgarbage('count')
 collectgarbage('stop')
 local clock=os.clock()
 local profiles,poses={},{}
 for _,pose in ipairs({'idle','sporeWarning','sporeRelease','jump','landing','recover'}) do
  local t=os.clock()
  profiles[#profiles+1]=ctx.C.canopySheetArt[pose].profiles.h48c32
  poses[pose]=(os.clock()-t)*1000
 end
 local elapsed=os.clock()-clock
 local transient=collectgarbage('count')-before
 collectgarbage('restart');collectgarbage('collect')
 return profiles,elapsed*1000,transient,collectgarbage('count')-before,poses
end"""

def sample(base,overlay):
    vm,ctx=load_engine(base,overlay)
    profiles,ms,transient,retained,poses=vm.eval(SAMPLE)(ctx)
    sha=hashlib.sha256()
    total=0
    for i in range(1,len(profiles)+1):
        profile=profiles[i]
        for j in range(1,len(profile.runs)+1):
            row=profile.runs[j]
            values=[row[k] for k in range(1,6)]
            sha.update(bytes(values[:4])+bytes.fromhex(values[4][1:]))
            total+=1
    return dict(sha256=sha.hexdigest(),count=total,ms=ms,allocKiB=transient,retainedKiB=retained,poseMs=dict(poses.items()))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['base','explicit','packed','output']: p.add_argument(name,type=Path)
    a=p.parse_args()
    out={}
    for _ in range(3):
        for key in ['base','explicit','packed']:
            out.setdefault(key,[]).append(sample(a.base,getattr(a,key)))
    assert {r['count'] for k in ['explicit','packed'] for r in out[k]}=={12636}
    assert len({r['sha256'] for k in ['explicit','packed'] for r in out[k]})==1
    a.output.write_text(json.dumps(out,indent=2)+'\n')

