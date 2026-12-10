"""Measure each tick of WA05 on the Web Lua and generate the physical-space overlay."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
import audit_boss_reaction_routes as engine
from audit_raiden_arm_geometry import enclosed_region, raster
from audit_wolf_spin_geometry import HOOK,WARN,HIT
from audit_wolf_spin_inputs import setup


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    vm,core=engine.L,engine.C
    vm.eval(HOOK)(vm.table(C=core))
    cases={}
    for facing in (-1,1):
        s,w,actor=setup(core,vm,480,facing,480)
        rows=[]
        overlay=None
        for t in range(1,193):
            vm.globals().spinHits=vm.table()
            core.step(s,1/60,vm.table())
            f=core.frame(s,'sprite','h64c32')
            hits=[list(i.values()) for i in vm.globals().spinHits.values()]
            attack=[(d.x+s.camera,d.y,d.w,d.h) for d in f.draws.values() if d.kind=='rect' and d.color==HIT]
            warned=any(d.kind=='rect' and d.color==WARN for d in f.draws.values())
            assert warned==(1<=t<84)
            ref=raster(hits)
            vis=enclosed_region(raster(attack))
            extra,missing=int((vis & ~ref).sum()),int((ref & ~vis).sum())
            assert not (extra or missing)
            rows.append([t,int(ref.sum()),extra,missing,actor.hp])
            if t==84:
                colors=np.array([[22,30,46],[230,96,73],[90,164,244],[112,225,163]],dtype=np.uint8)
                overlay=Image.fromarray(colors[vis.astype('uint8')+2*ref.astype('uint8')]).crop((230,315,730,500))
        assert [row[0] for row in rows if row[1]]==list(range(84,108))
        name='WA05-'+('L' if facing<0 else 'R')
        overlay.save(output/(name+'-overlap.png'))
        cases[name]={'ticks':rows,'failedTicks':0,'firstVisible':1,'firstHit':84,'leadSeconds':83/60}
    (output/'results.json').write_text(json.dumps({'cases':cases},separators=(',',':'))+'\n',encoding='utf8')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    run(p.parse_args().output)
