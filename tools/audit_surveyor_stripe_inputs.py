"""Capture first visible stripe and test walk, jump and mobile dodge using the actual hero."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(move,route,reaction,delay):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[29]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor')
    C.action(s,'story_accept:surveyor-inspection')
    C.enterStoryNode(s,'tide-calibration-hall')
    w=s.weeklySlots['original-tide-surveyor']
    w.intro,w.stage,w.sequence,w.transition=0,1,1 if move=='TS01' else 2,0
    a=s.actors[1]
    a.x,a.y,a.vy,a.ground,a.inv=480,480,0,True,0
    s.actors[2].hp=0
    step(s)
    c=w.cast
    assert c.move.id==move
    v=C.frame(s,'rect','standard').weeklyBoss
    assert len(v.zones)==1
    zone=v.zones[1]
    goal=zone.right+30
    first=c.tick
    hp=a.hp
    hits=[]
    for tick in range(first,c.move.recover):
        active=route!='idle' and tick>=first+reaction+delay
        if active and tick==first+reaction+delay:
            if route=='dodge':C.action(s,'dodge')
            if route=='jump':C.action(s,'jump')
        before=a.hp
        step(s,right=active and a.x<goal,jump=active and route=='jump')
        if a.hp<before:hits.append(dict(tick=tick+1,damage=before-a.hp,x=round(a.x,1)))
    return dict(move=move,reaction=reaction,latency=delay,route=route,cue=first,
                rect=[zone.left,zone.right,zone.top,zone.bottom],impact=c.move.warning,
                hits=hits,hp_before=hp,hp_after=a.hp,marked=bool(w.marks[a]))

if __name__=='__main__':
    rows=[run(move,route,r,d) for move in ('TS01','TS02') for route,r,d in [
        ('idle',0,0),*((route,r,d) for route in ('walk','jump','dodge') for r in (15,24) for d in (0,15,30))]]
    assert all(row['hits'] for row in rows if row['route']=='idle')
    print([(m,k,sum(not row['hits'] for row in rows if row['move']==m and row['route']==k)) for m in ('TS01','TS02') for k in ('walk','jump','dodge')])
    from argparse import ArgumentParser
    parser=ArgumentParser()
    parser.add_argument('--out',default=ROOT/'evidence/boss-geometry/surveyor-stripe-inputs.json',type=type(ROOT))
    parser.parse_args().out.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
