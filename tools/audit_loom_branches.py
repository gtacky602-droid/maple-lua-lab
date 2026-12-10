"""Audit all four original Loom attacks through the installed solo field step."""
import argparse
from collections import defaultdict
from itertools import groupby
import json
from pathlib import Path

from PIL import Image, ImageDraw

from audit_boss_geometry import ROOT, compare, overlay, rectangles
from audit_packed_roar import load_engine
from runtime import runtime


def ranges(values):
    return [[a[0], a[-1]] for _, group in groupby(enumerate(values), lambda it: it[1]-it[0])
            if (a := [v for i, v in group])]


def cases():
    for direction in (-1, 1):
        for move in ('LW01', 'LW02', 'LW03', 'LW04'):
            base = dict(move=move, direction=direction, rewired=move=='LW04',
                        x=298 if direction==1 else 662)
            yield f'{move}/{direction}/idle', dict(base,sampleTick=64 if move in ('LW01','LW04') else 70)
            if move=='LW04':
                yield f'{move}/{direction}/upper-control', dict(base,x=220 if direction==1 else 740,startY=376)
                yield f'{move}/{direction}/center-control', dict(base,x=480,startY=480)
            if move=='LW03':
                yield f'{move}/{direction}/timed-jump', dict(base,action='jump',inputAt=55)
            if move in ('LW01','LW04'):
                for part in (1, 2):
                    activation = 106 if part==2 and move=='LW01' else 64
                    if move=='LW01':
                        yield f'{move}/{direction}/precast-{part}', dict(base,before=part)
                    for offset in (-1, 0, 5, 11, 12):
                        yield f'{move}/{direction}/part-{part}@{activation+offset}', dict(
                            base,part=part,breakAt=activation+offset)
                yield f'{move}/{direction}/open@68', dict(base,part=1,both=True,breakAt=68)
            if move=='LW02':
                pos=35 if direction==1 else 925
                yield f'{move}/{direction}/clamp-and-move', dict(base,x=pos,inputAt=11,
                    action='right' if direction==1 else 'left')
            if move=='LW04':
                base=dict(base,x=480)
            cue={'LW01':4 if direction==1 else 46,'LW02':10,'LW03':10,'LW04':66}[move]
            for reaction in (15,24):
                for lag in (0,15,30):
                    action='jump' if move=='LW03' else 'left' if direction==-1 else 'right'
                    yield f'{move}/{direction}/r{reaction}-l{lag}', dict(
                        base,action=action,inputAt=cue+reaction+lag)


def audit(vm, core, observer, out):
    audit_case=vm.execute((ROOT/'tools/audit_loom_branches.lua').read_bytes())
    rows={}
    for name, options in cases():
        log,breaks,opened=audit_case(core,observer,vm.table_from(options))
        phases=defaultdict(lambda: defaultdict(list))
        hp_events=[]
        worst=0
        masks={}
        for n in range(1,len(log)+1):
            f=log[n]
            h=tuple(row[:4] for row in rectangles(f.hit))
            d=rectangles(f.draw)
            w=rectangles(f.tell)
            metrics=compare(h,d)
            error=metrics['invisible_area_px']+metrics['visual_only_area_px']
            worst=max(worst,error)
            if error:
                raise AssertionError((name,n,h,d,metrics))
            for key, shapes in [('active',d),('warning',w)]:
                for shape in shapes:
                    phases[shape][key].append(f.tick)
            if f.ink is not None and options['direction']==1:
                image=Image.new('RGB',(960,540),(24,33,49))
                pen=ImageDraw.Draw(image,'RGBA')
                for x,y,w,height,color in rectangles(f.ink):
                    if w>0 and height>0:
                        pen.rectangle((x,y,x+w-1,y+height-1), fill=color)
                image.save(out/f"{options['move']}-ink.png")
            if d and d not in masks: masks[d]=(h,d)
            if f.hp!=f.before: hp_events.append([f.tick,round(f.x,2),round(f.y,2),f.before,f.hp])
        zones=[dict(rect=list(shape), **{k:ranges(v) for k,v in states.items()})
               for shape, states in phases.items()]
        for zone in zones:
            if zone.get('active'):
                assert zone['active'][0][0]-zone['warning'][0][0]==60,(name,zone)
        if name.endswith('/1/idle'):
            for i,(hit,draw) in enumerate(masks.values(),1):
                overlay(out/f"{options['move']}-{i}.png",hit,draw)
        if name.endswith('/idle'):
            starts={'LW01':[64,106],'LW02':[70],'LW03':[70],'LW04':[64,64,126]}
            expected=starts[options['move']]
            assert sorted(z['active'][0][0] for z in zones)==expected,(name,zones)
            assert all(z['active']==[[a,a+11]] and z['warning']==[[a-60,a-1]]
                       for z in zones for a in [z['active'][0][0]])
        if name.endswith(('upper-control','center-control')):
            expect=64 if name.endswith('upper-control') else 126
            assert [(h[0],h[3]-h[4]) for h in hp_events]==[(expect,19)],(name,hp_events)
        if name.endswith('timed-jump'):
            assert not hp_events,(name,hp_events)
        if options.get('breakAt') or options.get('before'):
            expected=(2 if options['rewired'] else 0)+(2 if options.get('both') else 1)
            assert len(breaks)==expected,(name,len(breaks),expected)
        if options.get('both'):
            assert opened==780*(2 if options['rewired'] else 1),(name,opened)
        cameras=[log[i].camera for i in range(1,len(log)+1)]
        assert set(cameras)=={0},(name,min(cameras),max(cameras))
        rows[name]=dict(frames=len(log),maxPixelError=worst,
            openingFrames=opened,shuttleStrikes=[list(line)[:2] for line in rectangles(breaks)],
            hpEvents=hp_events,zones=zones,action=options.get('action'),
            inputTick=options.get('inputAt'),endX=round(log[len(log)].x,2))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--packed',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    if args.packed:
        vm,ctx=load_engine(args.packed,args.packed)
        core=ctx.C
        module=ctx.modules['weekly-loom']()
    else:
        vm,core=runtime()
        module=vm.execute((ROOT/'weekly-loom.lua').read_bytes())
    view_core=vm.eval('function(C) return setmetatable({},{__index=C}) end')(core)
    observer=module(view_core)
    rows=audit(vm,core,observer,args.out)
    (args.out/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1)+'\n',encoding='utf8')
    print(len(rows),'cases',sum(r['frames'] for r in rows.values()),'attack frames')
