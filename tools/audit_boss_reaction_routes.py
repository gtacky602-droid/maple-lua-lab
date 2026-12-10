"""Fixed-cast ordinary movement, with delayed reactions to observed/locked cues."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experience import LEVELS
from runtime import runtime

L, C = runtime()
empty=L.table()
def step(s, **controls):
    C.step(s,1/60,L.table_from(controls) if controls else empty)


def start(move, x=None, on_upper=False):
    s=C.new(12)
    C.action(s,'story_start')
    level=12 if move.startswith('FK07') else {'WA10':24,'TS07':30,'WM08':132,'CP09':144,'RN11':164,'XB08':112}[move]
    C.grantExp(s,LEVELS[level-1]['maple_reference_total_exp_to_reach'],'quest')
    a=s.actors[1]
    if move=='WA10':
        C.enterStoryNode(s,'mond-town')
        C.action(s,'story_accept:andrius-weekly-commission')
        C.enterStoryNode(s,'andrius-wolf-ring')
        r=s.weeklySlots['boss-29020101']
        # Isolate the requested cast, preserving the standard wolf tick and actor step.
        r.phase,r.stage,r.awakened,r.transitioned='combat','P2',True,True
        spec=next(v for v in json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())
                  ['weeklyBosses'] if v['controller']=='andrius')
        card=spec['moves'][move]
        r.cast=L.table(move=L.table_from(card),tick=0,origin=r.primary.x,originY=r.primary.y,
                       dir=-1,total=card['total'],variant='melee',seen=L.table_from([{}, {}, {}],recursive=True),
                       counts=L.table(),bolts=L.table())
    elif move=='WM08':
        C.enterStoryNode(s,'nod-town')
        C.enterStoryNode(s,'nod-false-moon-court')
        r,spec=C.currentWeeklyBoss(s)
        r.rest,r.index=0,list(spec.order.values()).index('WM08')+1
        a.x,a.y,a.vy,a.ground=245,339 if on_upper else 480,0,True
    elif move=='TS07':
        C.enterStoryNode(s,'liyue-harbor')
        C.action(s,'story_accept:surveyor-inspection')
        C.enterStoryNode(s,'tide-calibration-hall')
        r=s.weeklySlots['original-tide-surveyor']
        r.intro,r.stage,r.sequence,r.transition=0,3,1,0
    else:
        boss,hub,arena={
            'FK07-A':('farka','mond-town','mond-stygian-dual-court'),
            'FK07-B':('farka','mond-town','mond-stygian-dual-court'),
            'CP09':('capitano','snezhnaya-hub','sne-stygian-frost-court'),
            'RN11':('ronova','snezhnaya-hub','sne-stygian-last-gate'),
            'XB08':('xbalanque','natlan-hub','natlan-solar-court'),
        }[move]
        C.enterStoryNode(s,hub)
        C.action(s,'story_accept:stygian-'+boss+'-commission')
        C.enterStoryNode(s,arena)
        C.action(s,'stygian_start:'+boss+':normal:troupe')
        r=s.endgameRun
        if boss=='capitano':
            r.stage,r.initialFinale=3,True
        elif boss=='farka':
            r.stage,r.index,r.nextChain=3,2,move[-1]
        elif boss=='xbalanque':
            r.stage=3
            r.solo.XB06=True
        else:
            r.orders[1]=L.table_from([move])
    if x is not None:
        a.x=x
    if move=='TS07':
        step(s)
        assert r.cast.move.id=='TS07'
    elif move!='WA10':
        for _ in range(600):
            if r.cast:
                break
            step(s)
        assert r.cast.key==move.split('-')[0]
        if move.startswith('FK07'):
            assert r.cast.variant==move[-1]
    s.actors[2].hp=0
    a.inv=0
    return s,r,a


def edge_target(x, left, right, margin=22):
    if x < left-margin or x > right+margin:
        return x
    return left-margin if x-left < right-x else right+margin


def simulate(move, basis, reaction, delay, idle=False, policy='walk'):
    s,r,a=start(move,480 if move in ('WA10','TS07') else None,on_upper='upper' in basis)
    first_tell=60 if move=='WM08' else 1 if move in ('WA10','TS07') else 0
    if move=='WA10':
        cues=[(1 if basis=='visible_fixed_bounds' else 72,1)]
        last=179
    elif move=='WM08':
        cue=60 if 'instruction' in basis else 285 if 'shock' in basis else 150
        cues=[(cue,1)]
        last=371
    elif move=='TS07':
        cues=[(1,1),(80,2),(160,3)]
        last=239
    elif move=='CP09':
        cues=[(48,1),(150,2),(222,3),(294,4)]
        last=359
    elif move.startswith('FK07'):
        cues=[(30,1),(222 if move.endswith('A') else 246,2)]
        last=275 if move.endswith('A') else 380
    elif move=='XB08':
        cues=[(60,1),(156,2),(330,4)]
        last=401
    else:
        cues=[(24,1)]
        last=119
    target=a.x
    schedule=[]
    decisions=[]
    damage=[]
    positions=[]
    right_held=left_held=False
    for t in range(1 if move=='TS07' else 0,last+1):
        c=r.cast
        if c is None and damage:
            break
        assert (c.tick if move in ('WA10','TS07') else c.t)==t
        for cue, group in cues:
            if t!=cue or idle:
                continue
            if move=='WA10':
                # Valid from first draw tick even before the controller writes c.left/right.
                b=r.primary.x
                destination=edge_target(a.x,max(40,b-240),min(920,b+240))
            elif move=='WM08':
                view=C.frame(s,'rect','standard').weeklyBoss.falseMoon
                if 'instruction' in basis:
                    assert view.wardCue.needsGround and view.wardCue.remaining==300
                zones=view.wards
                target_zone=min(zones.values(),key=lambda z:abs((z.lo+z.hi)/2-a.x))
                destination=(target_zone.lo+target_zone.hi)/2
            elif move=='TS07':
                z=c.zones[group]
                destination=edge_target(a.x,z.left,z.right) if a.y-50 < z.bottom and a.y>z.top else a.x
            elif move=='CP09':
                z=c.shapes[group]
                if a.y-58 > z.bottom or a.y < z.top:
                    destination=a.x
                else:
                    destination=edge_target(a.x,z.left,z.right)
            elif move.startswith('FK07'):
                areas=C.frame(s,'rect','standard').endgameRun.areas
                low=[z for _,z in areas.items() if a.y-58<=z.bottom and a.y>=z.top]
                destination=edge_target(a.x,min(z.left for z in low),max(z.right for z in low)) if low else a.x
            elif move=='XB08':
                if group==2:
                    left,right=c.child.areas[2],c.child.areas[3]
                    destination=(left.right+right.left)/2
                else:
                    z=c.child.areas[group]
                    destination=edge_target(a.x,z.left,z.right)
            else:
                # The three columns lock together. Stand in the nearer gap.
                destination=c.mark+(-.8 if a.x<c.mark else .8)*r.spec.arena.unit
            arrival=t+reaction+delay
            schedule.append((arrival,destination))
            decisions.append(dict(cue=t,group=group,command_due=arrival,
                                  target_x=round(destination,2)))
        for due, dest in schedule:
            if due==t: target=dest
        left_held=a.x>target+2
        right_held=a.x<target-2
        uses_jump = policy in ('walk_and_jump','walk_jump_dodge')
        if uses_jump and schedule and not idle:
            # Experienced timing after a visible tell. Keep the reaction and
            # input delay even if the player knows which wave is coming.
            if move=='TS07':
                if len(schedule)>=2 and t>=schedule[1][0] and t<158 and a.ground and a.y<470:
                    C.action(s,'drop')
                for index,launch in ((0,48),(2,208)):
                    if len(schedule)>index and t==max(launch,schedule[index][0]):
                        C.action(s,'jump')
            if move.startswith('FK07') and t==max(84,schedule[0][0]):
                C.action(s,'jump')
            if move=='FK07-B' and len(schedule)>=2 and t==max(291,schedule[1][0]):
                C.action(s,'jump')
            if move=='WA10' and t==max(90,schedule[0][0]):
                C.action(s,'jump')
            if move=='CP09' and len(schedule)>=2 and t==max(192,schedule[1][0]):
                C.action(s,'jump')
            if move=='XB08' and len(schedule)>=2 and t==max(210,schedule[1][0]):
                C.action(s,'jump')
            if move=='XB08' and len(schedule)>=3 and t==max(372,schedule[2][0]):
                C.action(s,'jump')
        hp=a.hp
        if policy=='walk_jump_dodge' and move=='FK07-A' and len(schedule)>=2 and t==max(252,schedule[1][0]):
            C.action(s,'dodge')
        if policy=='walk_jump_dodge' and move=='XB08' and len(schedule)>=3 and t==max(385,schedule[2][0]):
            C.action(s,'dodge')
        if policy=='walk_and_drop' and schedule and t>=schedule[0][0] and a.ground and a.y<470:
            C.action(s,'drop')
        step(s,left=left_held,right=right_held,jump=uses_jump)
        if hp>a.hp:
            damage.append({'tick':t+1,'hp_before':hp,'hp_after':a.hp,'x':round(a.x,2),'feet':round(a.y,2)})
        if t in [v[0] for v in cues] or t in [v[0] for v in schedule] or t==last:
            positions.append([t+1,round(a.x,2),round(a.y,2),a.hp])
        if a.hp<=0:
            break
    return dict(move=move,basis=basis,policy=policy,first_visible_tick=first_tell,
                lock_tick={'WA10':72,'WM08':60}.get(move,cues[0][0]),
                reaction_ticks=reaction,input_delay_ticks=delay,idle_control=idle,
                no_damage=not damage,damage=damage,decisions=decisions,positions=positions)


if __name__=='__main__':
    suites=[('WA10','visible_fixed_bounds'),('WA10','formal_lock'),('CP09','lock_then_each_tell'),('RN11','formal_lock')]
    suites.extend([('XB08','lock_safe_lane_final_lock'),('TS07','each_fixed_wave_visible')])
    suites.extend((m,'child_direction_locks') for m in ('FK07-A','FK07-B'))
    suites.extend(('WM08',b) for b in ('instruction_upper','ward_opens_floor','ward_opens_upper','shock_telegraph_upper'))
    results=[]
    for move,basis in suites:
        policies=['walk'] if move=='RN11' else ['walk','walk_and_jump']
        if move=='WM08':
            policies=['walk','walk_and_drop'] if 'upper' in basis else ['walk']
        if move in ('XB08','FK07-A'):
            policies.append('walk_jump_dodge')
        rows=[simulate(move,basis,reaction,delay,policy=policy) for policy in policies
              for reaction in [15,24] for delay in [0,15,30]]
        control=simulate(move,basis,0,0,idle=True)
        assert control['damage'],(move,'idle did not test a hit')
        results.extend([control,*rows])
        print(move,basis,[r['no_damage'] for r in rows])
    out=ROOT/'evidence/boss-geometry/reaction-routes.json'
    out.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
