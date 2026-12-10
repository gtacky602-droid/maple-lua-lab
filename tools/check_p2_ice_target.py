"""Measure actual target endpoints when the actor walks between candidate and former locks."""

import argparse, json
from pathlib import Path
from measure_p2_boss_web import CASES, prepare, SESSIONS, roster
from runtime import runtime, native

p = argparse.ArgumentParser()
p.add_argument("--game-root", type=Path, required=True)
p.add_argument("--out", type=Path, required=True)
a = p.parse_args()
vm, c = runtime(p2_trial=True)
s = c.new(16)
SESSIONS["track"] = {"lua": vm, "core": c, "state": s}
case = CASES["andrius"]
prepare(
    "track",
    case,
    next(b for b in roster() if b["bossId"] == case["boss"]),
    "p2",
    7244183,
)
f = vm.execute("""return function(C,save,id,lock,x,walk)
 local s=C.restore(save,16);C.enterStoryNode(s,'andrius-wolf-ring')
 local w,spec=C.currentWeeklyBoss(s)
 spec.moves[id].lock=lock
 w.phase,w.stage,w.index,w.primary.x,w.cast='combat','P1',id=='WA04' and 4 or 5,480,nil
 local a=s.actors[1]; a.x,a.y,a.dir,a.ground=x,480,x<480 and 1 or -1,true;s.actors[2].hp=0
 for t=1,55 do C.step(s,1/60,{left=walk<0 and t>24,right=walk>0 and t>24}) end
 return {id=id,lock=lock,startX=x,walk=walk,left=w.cast.left,right=w.cast.right,finish=w.cast.finish}
end""")
save = c.checkpoint(s)
rows = [
    native(f(c, save, k, lock, x, d))
    for k, base in [("WA04", 42), ("WA05", 54)]
    for lock in [base, 24]
    for x in (300, 660)
    for d in (-1, 0, 1)
]
a.out.write_text(json.dumps(rows, indent=2), encoding="utf8")
