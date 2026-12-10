"""Check final native receipts and retain the small tables used in the PR."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

p=argparse.ArgumentParser()
p.add_argument("stage",type=Path)
p.add_argument("out",type=Path)
args=p.parse_args()
source=args.stage/"evidence"
out=args.out
out.mkdir(exist_ok=True,parents=True)
def read(path):
    return json.loads(path.read_bytes())
def copy(path,name):
    shutil.copyfile(path,out/name)
receipt=read(source/"MAPLE_R512-build.json")
assert receipt["baseStage"]=="MAPLE_R511" and receipt["loadTier"]=="high" and receipt["readbackScripts"]==57 and receipt["changedScripts"]==["MapleLogic010"]
assert receipt["sha256"]==hashlib.sha256((args.stage/"MAPLE_R512.gil").read_bytes()).hexdigest()
readback=args.stage/"work/MAPLE_R512/work/readback"
assert all(hashlib.sha256((readback/(name+".lua")).read_bytes()).hexdigest()==digest for name,digest in receipt["scriptHashes"].items())
report={}
for key in ("WS07","WS14"):
    moves=read(source/key/"contacts-and-foreground.json")
    for side,record in moves.items():
        assert record["ticks"]==record["foregroundFrames"] and record["allHpAndDamageFramesMatch"]
        assert record["minWidth"]==640 and record["peakRectangles"]<=5504
        assert record["newWidePanels"]==0 and record["oldWidePanels"]>0
        report[side]=record
    copy(source/key/(key+".png"),key+".png")
assert sum(r["foregroundFrames"] for r in report.values())==1740
(out/"foreground.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
geometry=read(source/"packed-geometry/geometry.json")["casts"]
assert all(r["pass"] and r["timing_error_frames"]==0 and not r["failed_ticks"] for r in geometry)
assert sum(r["frames_checked"] for r in geometry)==1740
(out/"packed").mkdir(exist_ok=True)
copy(source/"packed-geometry/geometry.json","packed/geometry.json")
for image in (source/"packed-geometry").glob("*.png"):copy(image,"packed/"+image.name)
edges=read(source/"contact-edges.json")
assert len(edges)==50 and sum(r["damage"]>0 for r in edges)==30
copy(source/"contact-edges.json","contact-edges.json")
copy(source/"walk.json","walk.json")
copy(source/"MAPLE_R512-build.json","MAPLE_R512-build.json")
for series,expected in (("field",50),("weekly",16)):
    f=source/"MAPLE_R512"/(series+"-regression")/"summary.json"
    results=read(f)
    assert len(results)==expected and all(r["status"]=="passed" for r in results.values())
    copy(f,series+".json")
f=source/"MAPLE_R512/ordinary-regression.json"
ordinary=read(f)
assert ordinary["matchingFrames"]==175 and not ordinary["differences"]
copy(f,"ordinary.json")
print(receipt["sha256"],"57 scripts, 1740 frames, 50 contacts, field/weekly/ordinary 50/16/175")
