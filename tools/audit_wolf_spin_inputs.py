"""Compare visible spin warnings with ordinary depth, walking speed and dodge at 60 Hz."""
import argparse
import gzip
import json
from pathlib import Path
import audit_boss_reaction_routes as engine
from audit_capitano_close_timing import packed_runtime
from experience import LEVELS

FLOOR=480
BOSS='boss-29020101'


def setup(core,vm,origin,facing,x,move_id='WA05'):
    state=core.new(12)
    core.action(state,'story_start')
    core.grantExp(state,LEVELS[23]['maple_reference_total_exp_to_reach'],'quest')
    core.enterStoryNode(state,'mond-town')
    core.action(state,'story_accept:andrius-weekly-commission')
    core.enterStoryNode(state,'andrius-wolf-ring')
    wolf,spec=core.currentWeeklyBoss(state)
    wolf.phase,wolf.stage,wolf.index='combat','P1',1
    wolf.transitioned=True
    wolf.primary.x=origin
    wolf.primary.dir=facing
    move=spec.moves[move_id]
    wolf.cast=vm.table(move=move,tick=0,origin=origin,originY=FLOOR,dir=facing,total=move.total,variant='melee',
                       seen=vm.table_from([{}, {}, {}],recursive=True),counts=vm.table(),bolts=vm.table())
    actor=state.actors[1]
    actor.x,actor.y,actor.vy,actor.ground,actor.inv=x,FLOOR,0,True,0
    state.actors[2].hp=0
    return state,wolf,actor


def warning(core,vm,origin,facing):
    state,wolf,_=setup(core,vm,origin,facing,origin)
    empty=vm.table()
    for t in range(1,85):
        core.step(state,1/60,empty)
        frame=core.frame(state,'sprite','h48c32')
        lines=[d for d in frame.draws.values() if d.kind=='rect']
        tops=[d for d in lines if d.color=='#85e5ff' and d.y==360 and d.w>100 and d.h==2]
        if tops:
            return dict(tick=t,left=tops[0].x+state.camera,right=tops[0].x+state.camera+tops[0].w,source='outline')
        dots=[d for d in lines if d.color=='#74ddff' and d.y==476 and d.h==3 and d.w<=9]
        if len(dots)>=7:
            return dict(tick=t,left=min(d.x for d in dots)+state.camera,right=max(d.x+d.w for d in dots)+state.camera,source='dots')
    raise AssertionError('The move has no visible warning before it hits')


def route(core,vm,origin,facing,x,seen,reaction,delay,use_dodge):
    state,wolf,actor=setup(core,vm,origin,facing,x)
    # A narrow wall recess still protects a ten-pixel half-width actor.
    options=[max(20,seen['left']-17),min(940,seen['right']+17)]
    options=[v for v in options if v+10<=seen['left'] or v-10>=seen['right']]
    assert options
    dest=min(options,key=lambda v:abs(v-x)) if seen['left']-10<=x<=seen['right']+10 else x
    begin=seen['tick']+reaction+delay
    steps={k:vm.table_from(v) for k,v in [('wait',{}),('left',{'left':True}),('right',{'right':True})]}
    hits=[]
    for t in range(1,109):
        direction='wait'
        if t>begin and abs(dest-actor.x)>2:
            direction='left' if dest<actor.x else 'right'
        before=actor.hp
        if use_dodge and t==begin+2 and direction!='wait':
            core.action(state,'dodge')
        core.step(state,1/60,steps[direction])
        if before!=actor.hp:
            hits.append([t,before,actor.hp,round(actor.x,2)])
    return [round(x,2),reaction,delay,use_dodge,hits]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('--packed',type=Path)
    parser.add_argument('--full',action='store_true')
    args=parser.parse_args()
    if args.packed:
        ctx,vm=packed_runtime(args.packed,args.packed.parent,args.packed.stem)
        core=ctx.C
    else:
        vm,core=engine.L,engine.C
    out={}
    for origin in ((210,480,750) if args.full else (480,)):
        for facing in (-1,1):
            observed=warning(core,vm,origin,facing)
            center=origin+facing*30.8
            xs=sorted(set(range(20,941,20))|{center}) if args.full else [center,origin,center-45,center+45]
            rows=[]
            for x in xs:
                for reaction,lag in ([(15,0),(15,15),(15,30),(24,0),(24,15),(24,30)] if args.full and origin==480 else [(24,30)]):
                    for dodge in (False,True):
                        rows.append(route(core,vm,origin,facing,x,observed,reaction,lag,dodge))
            unsafe=[[x,r,d] for x,r,d in {tuple(v[:3]) for v in rows} if all(row[-1] for row in rows if row[:3]==[x,r,d])]
            out[f'{origin}/{facing}']=dict(warning=observed,routes=rows,noSafeRoute=sorted(unsafe))
            print(origin,facing,observed,len(rows),'unsolved',len(unsafe),sorted(unsafe)[:3],flush=True)
    dest=args.output
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_bytes(gzip.compress(json.dumps(out,separators=(',',':')).encode(),mtime=0))


if __name__=='__main__':main()
