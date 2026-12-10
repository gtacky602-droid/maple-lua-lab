"""Compare command counts and actual attack submissions on every frame across two controller sources."""
import argparse
import json
import subprocess
from audit_boss_geometry import ROOT,SIGNORA,read,rectangles,runtime

def render(ref):
    lua,core=runtime()
    def module(name):
        data=(ROOT/(name+'.lua')).read_bytes()
        if name=='weekly-signora' and ref:
            data=subprocess.check_output(['git','show',ref+':weekly-signora.lua'],cwd=ROOT)
        if name=='tools/audit_signora_shapes':
            anchor=b'return t,frame.hit,frame.damage,frame.warning'
            assert data.count(anchor)==1
            data=data.replace(anchor,anchor+b',#f.draws')
        return lua.execute(data.decode('utf8'))
    start=module('tools/audit_boss_geometry')(core,module,False)
    spec=next(x for x in read('weekly-boss-spawns.json')['weeklyBosses'] if x['controller']=='signora')
    state={}
    for move in SIGNORA:
        for direction in (-1,1):
            step,lo,hi=start(lua.table_from(spec,recursive=True),move,direction)
            samples=[]
            for tick in range(lo,hi+1):
                clock,hit,_,_,commands=step(tick)
                assert clock==tick
                samples.append((rectangles(hit),commands))
            state[move,direction]=samples
    return state

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--before',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    before,after=render(args.before),render(None)
    rows=[]
    for (move,facing),frames in before.items():
        updated=after[move,facing]
        assert len(frames)==len(updated)
        assert all(a==b for a,b in zip(frames,updated)),(move,facing)
        rows.append(dict(move=move,facing=facing,compared=len(frames),
                         maximum_commands=max(num for _,num in frames)))
    from pathlib import Path
    Path(args.out).write_text(json.dumps(dict(compared=sum(r['compared'] for r in rows),cases=rows,
        identical_hit_rectangles=True,identical_command_count_every_frame=True,
        scope='Signora boss and environment layer; character body drawing suppressed in both'),indent=2)+'\n',encoding='utf8')
