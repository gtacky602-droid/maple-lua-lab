"""Stationary control and six latency conditions for three Signora zone attacks."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(move,basis,reaction,delay,idle):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[43]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'inazuma-town')
    C.action(s,'story_accept:signora-weekly-commission')
    C.enterStoryNode(s,'signora-ten-shrine-arena')
    w,spec=C.currentWeeklyBoss(s)
    s.actors[2].hp=0
    a=s.actors[1]
    order=2 if move=='WS14' else 1
    w.stage='pyro' if order==2 else 'cryo'
    w.index=list(spec.orders[order].values()).index(move)+1
    w.rest=0
    a.x,a.y,a.vy,a.ground,a.inv=480,480,0,True,0
    step(s)
    c=w.cast
    assert c.key==move
    cue=c.move.locks[1] if basis=='lock' else 0
    hits=[]
    hp=a.hp
    dest=60
    for t in range(c.move.recovery):
        if t==cue:
            f=C.frame(s,'rect','standard')
            warning=[d for d in f.draws.values() if d.kind=='rect' and d.color=='#ffecb1']
            assert warning
            # The triple wave of WS14 sweeps back and forth across the arena.
            # Withdraw toward the closest outward edge; for the targeted circles leave the mark.
            rect=warning[0]
            center=rect.x+rect.w/2+s.camera
            dest=60 if a.x<=center else 900
        before=a.hp
        walk=not idle and t>=cue+reaction+delay
        step(s,left=walk and a.x>dest+2,right=walk and a.x<dest-2)
        if a.hp<before:hits.append(dict(tick=t+1,damage=before-a.hp,x=round(a.x,1),y=round(a.y,1)))
    return dict(move=move,basis=basis,reaction=reaction,latency=delay,idle=idle,
                first_floor_mark=0,lock=c.move.locks[1],cue=cue,goal=dest,hits=hits,hp_before=hp,hp_after=a.hp)

if __name__=='__main__':
    rows=[run(m,b,r,d,i) for m in ('WS06','WS07','WS14') for b,r,d,i in [
        ('first',0,0,True),*((b,r,d,False) for b in ('first','lock') for r in (15,24) for d in (0,15,30))]]
    assert all(row['hits'] for row in rows if row['idle'])
    for move in ('WS06','WS07','WS14'):
        print(move,[sum(not x['hits'] for x in rows if x['move']==move and x['basis']==b and not x['idle']) for b in ('first','lock')])
    from argparse import ArgumentParser
    parser=ArgumentParser()
    parser.add_argument('--out',default=ROOT/'evidence/boss-geometry/signora-inputs.json',type=type(ROOT))
    parser.parse_args().out.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
