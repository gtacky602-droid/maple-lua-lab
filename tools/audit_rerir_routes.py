"""Run the extreme Rerir duel under the six requested input delays."""
import argparse
import json
from pathlib import Path
from audit_boss_geometry import ROOT
from audit_packed_roar import load_engine
from experience import LEVELS
from runtime import native,runtime

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory",type=Path);p.add_argument("--packed",type=Path)
    args=p.parse_args()
    if args.packed:
        lua,ctx=load_engine(args.packed,args.packed);core=ctx.C
        def module(key):return ctx.modules[key]()
    else:
        lua,core=runtime()
        def module(key):return lua.execute((ROOT/(key+".lua")).read_bytes())
    run=lua.execute((ROOT/"tools/audit_rerir_routes.lua").read_bytes())(
        core,module("stygian-rerir-moves"),module("stygian-geometry"),LEVELS[192]["maple_reference_total_exp_to_reach"])
    result={}
    for name,geometry in json.loads((args.directory/"geometry.json").read_bytes()).items():
        key,*variant,facing=name.split("-")
        if key=="RR12":continue
        side=-1 if facing=="L" else 1
        rows=[]
        tasks=[("idle",0,0)]
        for route in (["lights"] if key in ("RR09","RR13") else ["out","cross"]+(["lamp"] if key=="RR05" else [])):
            tasks.extend((route,r,d) for r in (15,24) for d in (0,15,30))
        for route,r,d in tasks:
            cue=120 if route=="lights" else geometry["firstCue"]
            hits,takes,protected=run(key,variant[0] if variant else None,side,cue,r,d,route)
            rows.append({"route":route,"reaction":r,"delay":d,"cue":cue,"hits":native(hits),"lights":native(takes),"protected":protected})
        result[name]=rows
    (args.directory/"routes.json").write_text(json.dumps(result,separators=(",",":"))+"\n",encoding="utf8")
    print(sum(map(len,result.values())))
if __name__=="__main__":main()
