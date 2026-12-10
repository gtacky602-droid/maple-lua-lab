"""Cross-check the stored old, candidate, P2 and packed observations."""
import json
from pathlib import Path
import sys

folder=Path(sys.argv[1])
def rows(name):
    return json.loads((folder/(name+".json")).read_bytes())
old,standard,p2,packed=(rows(name) for name in ("old","standard","p2","packed-smoke"))
assert len(old)==50 and len(standard)==len(p2)==len(packed)==350
for old_route, stationary in zip(old,[r for r in standard if not r["walk"]],strict=True):
    assert old_route["activeWindows"]==stationary["activeWindows"] and old_route["hits"]==stationary["hits"]
    assert max(abs(a-b) for a,b in zip(old_route["bounds"],stationary["bounds"]))<1e-9
for current,trial,compiled in zip(standard,p2,packed,strict=True):
    assert current==compiled
    for k in ("mode","start","bossStart","activeWindows","warning","bounds","delivered","safe"):
        assert current[k]==trial[k]
assert min(r["spare"] for r in standard if r["walk"] and r["delay"]==30 and r["reaction"]==24)==10
print("50 stationary pre/post controls; 300 escapes each for standard, P2 and packed module; minimum 10 ticks.")
if (folder/"r510.json").exists():
    assert rows("parent-r509")==old
    assert rows("r510")==standard
    print("R509 and R510 full readback matches all 50 and 350 corresponding Web trials.")
