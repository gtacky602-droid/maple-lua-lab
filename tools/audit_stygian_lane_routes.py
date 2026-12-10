"""Replay floor routes for three extreme threats using their live hint, lock and hit ticks."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(move,offset,basis,reaction,delay,idle=False,route='walk'):
    solar=move=='XB05'
    boss,hub,arena,level=('xbalanque','natlan-hub','natlan-solar-court',188) if solar else (
        'capitano','snezhnaya-hub','sne-stygian-frost-court',195)
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[level-1]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,hub)
    C.action(s,'story_accept:stygian-'+boss+'-commission')
    C.enterStoryNode(s,arena)
    C.action(s,'stygian_start:'+boss+':extreme:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    w.stage=2
    w.index=list(w.rules.p2Order.values()).index(move)+1
    start=w.boss.x-offset
    a.x,a.y,a.ground,a.inv=start,480,True,0
    while not w.cast:step(s)
    c=w.cast
    assert c.key==move
    lock=int(c.data.locks[1] if solar else c.data.lock)
    first=c.data.windows[1][1]
    last=c.data.windows[len(c.data.windows)][2]
    cue=0 if basis=='first' else lock
    hits=[]
    observations=[]
    goal=None
    hp=a.hp
    for t in range(last+1):
        if t in (0,lock,first):
            f=C.frame(s,'rect','standard').endgameRun
            observations.append(dict(tick=t,hint=f.hint))
        if t==cue:
            if solar:
                goal=w.spec.arena.left+8
            elif move=='CP07':
                goal=w.boss.x+24
            else:
                # Stand in the open half-space between the center line and its neighbor.
                goal=(c.shapes[1].left+c.shapes[3].right)/2
        walk=not idle and t>=cue+reaction+delay
        before=a.hp
        if walk and route=='dodge' and t==max(cue+reaction+delay,first-5):
            C.action(s,'dodge')
        step(s,left=walk and a.x>goal+2,right=walk and a.x<goal-2)
        if a.hp<before:hits.append(dict(tick=t+1,damage=before-a.hp,x=round(a.x,1)))
    return dict(move=move,mode='extreme',route=route,offset=offset,basis=basis,reaction=reaction,latency=delay,
                cue=cue,lock=lock,active_end=last,idle=idle,cast_damage=c.child.damage if solar else c.damage,hits=hits,
                hp_before=hp,hp_after=a.hp,goal=goal,hints=observations)

if __name__=='__main__':
    rows=[run(move,offset,b,r,d,idle) for move,offset in [('CP06',80),('CP07',160),('XB05',80)]
          for b,r,d,idle in [('first',0,0,True),*((b,r,d,False) for b in ('first','lock') for r in (15,24) for d in (0,15,30))]]
    for move in ('CP06','CP07','XB05'):
        print(move,[sum(not row['hits'] for row in rows if row['move']==move and row['basis']==b and not row['idle']) for b in ('first','lock')],
              [row['hits'] for row in rows if row['move']==move and row['idle']])
    assert all(row['hits'] for row in rows if row['idle'])
    (ROOT/'evidence/boss-geometry/stygian-extreme-lane-inputs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
