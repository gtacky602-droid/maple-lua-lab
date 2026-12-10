"""Test delayed walks out of / across both melee attacks at both facings."""
import argparse,json
from pathlib import Path
from audit_packed_roar import load_engine
from render_rerir_order18 import ROOT
from experience import LEVELS

def run(stage,override):
    directory=stage.parent/'work'/stage.stem/'work/readback'
    lua,ctx=load_engine(directory,override or directory)
    probe=(ROOT/'tools/audit_rerir_frontal.lua').read_text('utf8')
    old="r.stage=key=='RR01' and 1 or 2"
    assert probe.count(old)==1
    probe=probe.replace(old,"r.stage=1")
    call=lua.execute(probe)(ctx.C,*[ctx.modules[k]() for k in ('stygian-geometry','stygian-rerir-moves','stygian-rerir-view')],LEVELS[192]['maple_reference_total_exp_to_reach'])
    results=[]
    for key in ('RR01','RR02'):
        for center,delta in ((68,60),(480,-60),(480,60),(892,-60)):
            for route,r,d in [('idle',0,0)]+[(p,r,d) for p in ('out','cross') for r in (15,24) for d in (0,15,30)]:
                results.append([key,center,delta,route,r,d,*call(key,center,center+delta,route,r,d,False)])
    return results

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('before',type=Path);ap.add_argument('after',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--overlay',type=Path);a=ap.parse_args()
    base=run(a.before,None);after=run(a.after,a.overlay);assert base==after
    result=dict(columns=['move','bossX','offset','walk','reaction','delay','cue','lock','direction','firstActive','firstHit','hits','damage'],rows=after)
    a.out.write_text(json.dumps(result,separators=(',',':'))+'\n',encoding='utf8')
if __name__=='__main__':main()
