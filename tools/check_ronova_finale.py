"""Run the remaining final-verdict branches on R519 and the candidate's real Lua."""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from runtime import native,runtime
from experience import LEVELS
from audit_ronova_order19 import stage
from test_weekly_composed_tiles import pixels
OUT=ROOT/'evidence/boss-geometry/ronova-finale'
SOURCE='70f208cd6f28985009b9fa90b12e487a5b9a1fb7'


def check(row,result,latest):
    tick=row['t']
    assert row['show']==row['expect'],('shadow presentation',tick,row)
    eligible=not row['exempt'] and not row['wipe'] and 612<=tick<=840
    left=math.ceil(result['left']-.5)
    right=math.floor(result['right']-.5)+1
    expected={x for x in range(left,right) if not row['gateX'] or abs(x+.5-row['gateX'])>result['radius']} if eligible else set()
    def columns(items):
        return {x for start,width in items for x in range(math.ceil(start-.5),math.ceil(start+width-.5))}
    marked,active=columns(row['rail']),columns(row['active'])
    if latest:
        assert marked==expected,(tick,'floor',len(marked),len(expected))
        assert active==(expected if tick==840 else set()),(tick,'impact')
        assert not row['legacy']
        assert row['gate']==(row['gateX'] if eligible else 0)
        if row['gate']:
            assert row['inside']==(abs(row['x']-row['gate'])<=result['radius'])
    return bool(row['legacy'] and tick!=840)


def run(args):
    if args.web:
        read=Path.read_text
        old=subprocess.check_output(['git','show',SOURCE+':stygian-ronova-view.lua'],cwd=ROOT).decode()
        with patch.object(Path,'read_text',lambda p,*a,**k:old if p==ROOT/'stygian-ronova-view.lua' else read(p,*a,**k)):
            before=runtime()
        envs=[(*before,None,None),(*runtime(),None,None)]
    else:
        envs=[stage(args.before),stage(args.after)]
    probes=[vm.execute((ROOT/'tools/probe_ronova_finale.lua').read_text('utf8')) for vm,*_ in envs]
    cases={};routes=[];boundaries=[];photos={};stats={}
    def pair(start,policy,reaction=24,delay=30,offset=0,height=0,full=False):
        runs=[]
        for i,((vm,C,ctx,_),probe) in enumerate(zip(envs,probes)):
            def capture(t,frame):
                rs,w=ctx.fitForeground(frame,5504)
                assert len(rs)<=5504
                name=f'{policy}-{t}-R{519+i}'
                photos[name]=pixels(rs,w).resize((480,270),Image.Resampling.NEAREST)
                stats[name]=dict(width=w,runs=len(rs))
            save=capture if full and ctx and policy=='walk' and start==206 else None
            runs.append(native(probe(C,LEVELS[199]['maple_reference_total_exp_to_reach'],start,policy,reaction,delay,offset,height,full,save)))
        a,b=runs
        oldrows,newrows=a.pop('frames'),b.pop('frames')
        marks=a.pop('marks'),b.pop('marks')
        oldVerdict=a.pop('verdict',None);newVerdict=b.pop('verdict',None)
        assert oldVerdict is None or oldVerdict==newVerdict
        assert a==b,(policy,'HP, life, phase, actor, judgement or completion',a,b)
        b['verdict']=newVerdict
        assert b['completed'],(policy,'no terminal transition')
        if full:
            assert len(oldrows)==len(newrows)
            bad=0
            for x,y in zip(oldrows,newrows,strict=True):
                bad+=check(x,a,False)
                check(y,b,True)
            cases[f"RN08-{'L' if start<480 else 'R'}-{policy}"]=dict(failedTicks=0,frames=len(newrows),oldLateStrikeFrames=bad,oldMarkers=marks[0],markers=marks[1],**b)
        return b
    for start in (206,754):
        for mode in ('walk','outside','idle','one','dodge','prior','wipe'):
            got=pair(start,mode,full=True)
            expected=dict(walk='gate',outside='down',idle='down',one='down',dodge='avoided',prior='prior-down')
            if mode in expected:assert got.get('verdict')==expected[mode],(start,mode,got)
            if mode=='wipe':assert got['waived'] or not got.get('after')
        for reaction in (15,24):
            for delay in (0,15,30):
                for mode in ('walk','outside'):
                    got=pair(start,mode,reaction,delay)
                    assert got['verdict']==('gate' if mode=='walk' else 'down')
                    routes.append(dict(start=start,policy=mode,reaction=reaction,lag=delay,**got))
        for index,gate in enumerate(got['gateSlots'],1):
            row=pair(start,f'boundary{index}',full=start==206)
            assert row['gate']==gate
        for side in (-1,1):
            for tolerance in (-.01,0,.01):
                for height in (0,150):
                    radius=got['radius'];offset=side*(radius+tolerance)
                    for index,gate in enumerate(got['gateSlots'],1):
                        row=pair(start,f'boundary{index}',offset=offset,height=height)
                        assert row['gate']==gate
                        dx=abs(row['before']['x']-row['gate'])
                        # Exact fractional gate edges can round outward on some anchors.
                        assert row['verdict']==('gate' if dx<=radius else 'down'),(start,side,tolerance,height,row)
                        boundaries.append(dict(start=start,side=side,tolerance=tolerance,height=height,dx=dx,verdict=row['verdict'],before=row['before'],after=row['after']))
    OUT.mkdir(exist_ok=True)
    mode='web' if args.web else 'results'
    (OUT/(mode+'.json')).write_text(json.dumps(dict(cases=cases,inputs=routes,boundaries=boundaries,foreground=stats),ensure_ascii=False,indent=2)+'\n','utf8')
    if photos:
        img=Image.new('RGB',(960,3*292),'#202532');draw=ImageDraw.Draw(img)
        for n,t in enumerate((839,840,841)):
            for i in (0,1):
                label=f'walk-{t}-R{519+i}';x,y=i*480,n*292
                draw.text((x+5,y+3),label,fill='white');img.paste(photos[label],(x,y+22))
        img.save(OUT/'gate.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--web',action='store_true')
    for key in ('before','after'):p.add_argument('--'+key,type=Path)
    run(p.parse_args())
