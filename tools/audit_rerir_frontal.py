"""Compare frontal tells at both walls and in close range using the actual packed movement."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from audit_boss_geometry import ROOT
from audit_packed_roar import load_engine
from experience import LEVELS
from runtime import runtime

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path);p.add_argument("--stage",type=Path);p.add_argument("--overlay",type=Path)
    p.add_argument("--floor",action="store_true")
    args=p.parse_args()
    if args.stage:
        directory=args.stage.parent/"work"/args.stage.stem/"work/readback"
        lua,ctx=load_engine(directory,args.overlay or directory);core=ctx.C
        def module(name):return ctx.modules[name]()
    else:
        lua,core=runtime()
        def module(name):return lua.execute((ROOT/(name+".lua")).read_bytes())
    run=lua.execute((ROOT/"tools/audit_rerir_frontal.lua").read_bytes())(core,module("stygian-geometry"),module("stygian-rerir-moves"),module("stygian-rerir-view"),LEVELS[192]["maple_reference_total_exp_to_reach"])
    output={}
    for key in ("RR01","RR06","RR10"):
        rows=[]
        for bx in ((68,152,480,808,892) if args.floor else (152,480,808)):
            for ax in (range(40,921,8) if args.floor else [bx-80,bx-32,bx-8,bx+8,bx+32,bx+80]+([44] if bx==152 else [916] if bx==808 else [])):
                for route,reaction,lag in ([("out",24,30),("cross",24,30)] if args.floor else [("idle",0,0)]+[(route,r,d) for route in ("out","cross") for r in (15,24) for d in (0,15,30)]):
                    result=run(key,bx,ax,route,reaction,lag,False)
                    rows.append([bx,ax,route,reaction,lag,*result])
                    if not args.floor and reaction==24 and lag==30:
                        assert result==run(key,bx,ax,route,reaction,lag,True),(key,bx,ax,route)
        output[key]=rows
        groups=defaultdict(list)
        for bx,ax,route,r,d,*obs in rows:
            if route!="idle": groups[(bx,ax,r,d)].append(obs[-1])
        print(key,sum(min(v)==0 for v in groups.values()),len(groups),rows[0][5:9])
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(output,separators=(",",":"))+"\n",encoding="utf8")
if __name__=="__main__":main()
