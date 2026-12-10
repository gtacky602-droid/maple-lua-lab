"""Replay two trial routes and retain per-member terminal threat display and HP."""
import argparse
import json
from pathlib import Path
from audit_boss_geometry import ROOT
from audit_packed_roar import load_engine
from experience import LEVELS
from runtime import native,runtime

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path);p.add_argument("--stage",type=Path)
    p.add_argument("--overlay",type=Path);p.add_argument("--original",action="store_true")
    args=p.parse_args()
    if args.stage:
        packed=args.stage.parent/"work"/args.stage.stem/"work/readback"
        lua,ctx=load_engine(packed,args.overlay or packed);core=ctx.C
    else:
        lua,core=runtime()
    make=lua.execute((ROOT/"tools/audit_rerir_burst.lua").read_bytes())
    rows={}
    for key in ["RR09","RR13"]:
        for side in [-1,1]:
            for target in range(4):
                for reaction in [15,24]:
                    for lag in [0,15,30]:
                        for dodge in ([False,True] if target==0 and reaction==24 and lag==30 else [False]):
                            name=f"{key}-{'L' if side<0 else 'R'}-lights{target}-r{reaction}-d{lag}"+("-dodge" if dodge else "")
                            record=native(make(core,LEVELS[192]["maple_reference_total_exp_to_reach"],key,side,target,reaction,lag,dodge)(None,1020))
                            assert len(record["takes"])==target,name
                            assert record["protected"]==(target==3) and record["hpBefore"]-record["hpAfter"]==record["damage"]
                            assert len(record["events"])==1,name
                            if target==3:assert record["damage"]==0 and record["shield"]==[[959,1019]],name
                            elif not dodge:assert record["damage"]>0,name
                            if not args.original:
                                assert record["reported"]==record["damage"],name
                                danger=record["danger"] or []
                                expected=[] if target==3 else [[1008,1008]]
                                assert danger==expected,(name,danger)
                                periods=[(e["first"],e["last"],e["tone"]) for e in (record["boundaries"] or [])]
                                assert periods==([] if target==3 else [(960,1007,"tell"),(1008,1008,"hit")]),(name,periods)
                            rows[name]=record
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(rows,separators=(",",":"))+"\n",encoding="utf8")
    print("cases",len(rows),"failed-light contacts", sorted({r["damage"] for r in rows.values() if not r["protected"]}))
if __name__=="__main__":main()
