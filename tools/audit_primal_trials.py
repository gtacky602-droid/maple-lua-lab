"""Exercise the packed Primal Fire controller, hit and warning edges before/after floor cuts."""
import argparse,gzip,json
from pathlib import Path
from audit_packed_roar import ROOT,load_engine
from experience import LEVELS
from runtime import native,runtime

def prepare(base,overlay):
    if base:
        vm,ctx=load_engine(base,overlay or base);core=ctx.C
        source=((overlay or base)/'MapleLogic011.lua').read_text(encoding='utf8')
        name='modules["weekly-primal-fire"]=function()'
        section=source[source.index(name):]
        section=section[:section.index('modules["',len(name))]
        anchor='local function aj(s,w,spec)'
        assert section.count(anchor)==1
        section=section.replace(anchor,'u.probe=aO\n'+anchor)
        ctrl=vm.execute('local modules={}\n'+section+'return modules["weekly-primal-fire"]()')(core)
    else:
        vm,core=runtime()
        source=(ROOT/'weekly-primal-fire.lua').read_text(encoding='utf8')
        anchor=' local function resolveErosion(s,w,spec)'
        assert source.count(anchor)==1
        ctrl=vm.execute(source.replace(anchor,' controller.probe=strike\n'+anchor))(core)
    init,run=vm.execute((ROOT/'tools/audit_primal_trials.lua').read_bytes())(core,ctrl,LEVELS[103]['maple_reference_total_exp_to_reach'])
    return vm,core,init,run

def audit(baseline,overlay,out):
    _,_,_,run=prepare(baseline,overlay)
    result={}
    for cuts in [0,1,3]:
        for origin in ['WG14','WG16']:
            for side in [-1,1]:
                result[f'{origin}/{cuts}/{side}']=[native(v) for v in run(cuts,origin,side)]
    out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
    print(len(result),sum(len(v[0]) for v in result.values()))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('out',type=Path);p.add_argument('--packed',type=Path);p.add_argument('--overlay',type=Path)
    a=p.parse_args();audit(a.packed,a.overlay,a.out)
