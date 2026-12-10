"""Measure visible WA07 and WA03 warnings with real walk, jump, and dodge inputs."""
import argparse
import json
import sys
from itertools import product
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--game-root", required=True, type=Path)
p.add_argument("--out", required=True, type=Path)
p.add_argument("--wave-lock", type=int, default=54)
p.add_argument("--leap-lock", type=int, default=48)
args=p.parse_args()
sys.path[:0]=[str(args.game_root/"tools"),str(args.game_root)]
from measure_p2_boss_web import CASES, SESSIONS, prepare, roster
from runtime import native, runtime

lua, core=runtime(p2_trial=True)
s=core.new(16)
SESSIONS["waves"]={"lua":lua,"core":core,"state":s}
case=CASES["andrius"]
prepare("waves",case,next(r for r in roster() if r["bossId"]==case["boss"]),"p2",7244243)
_,spec=core.currentWeeklyBoss(s)
assert (spec.moves["WA07"].lock,spec.moves["WA03"].lock)==(54,48)
spec.moves["WA07"].lock=args.wave_lock
spec.moves["WA03"].lock=args.leap_lock
base=core.checkpoint(s)
audit=lua.execute(Path(__file__).with_suffix(".lua").read_text(encoding="utf-8-sig"))
rows=[]
for ident,(x,high) in product(["WA07","WA03"],[(i,False) for i in [75,160,400,410,550,560,800,885]]+[(160,True),(800,True)]):
    def take(re,lag,sample,route):
        row=native(audit(core,base,ident,x,high,re,lag,sample,route))
        row["hits"]=row["hits"] or []
        rows.append(row)
        return row
    still=take(0,0,0,"still")
    for re,lag,sample,route in product([15,24],[0,15,30],[0,5],["walk","jump","dodge","shelter"]):
        row=take(re,lag,sample,route)
        assert row["input"]==row["cue"]+re+lag+sample
        if still["hits"]:
            row["lead"]=still["hits"][0]["f"]-row["input"]
args.out.parent.mkdir(parents=True,exist_ok=True)
args.out.write_text(json.dumps(rows,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf8")
print(len(rows),"rows")
