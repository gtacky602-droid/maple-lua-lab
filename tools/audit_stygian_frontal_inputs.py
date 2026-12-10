"""Test CP04 and XB06 by crossing behind the boss on cue or waiting for facing lock."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

CASES={'CP04':('capitano','snezhnaya-hub','sne-stygian-frost-court',144,24,66),
       'XB06':('xbalanque','natlan-hub','natlan-solar-court',112,42,90)}

def run(move,basis,reaction,delay,idle):
    boss,hub,arena,level,lock,impact=CASES[move]
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[level-1]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,hub);C.action(s,'story_accept:stygian-'+boss+'-commission')
    C.enterStoryNode(s,arena);C.action(s,'stygian_start:'+boss+':normal:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    w.rest=0
    if boss=='capitano':
        w.index=list(w.spec.p1Order.values()).index(move)+1
    else:
        w.stage=3
    a.x,a.y,a.ground,a.inv=w.boss.x-80,480,True,0
    while not w.cast:step(s)
    c=w.cast
    assert c.key==move
    cue=0 if basis=='first' else lock
    start=a.x
    goal=None
    hp=a.hp
    hits=[]
    for t in range(impact+14):
        if t==cue:
            f=C.frame(s,'rect','standard').endgameRun
            assert f
            goal=w.boss.x+55 if w.boss.x>=a.x else w.boss.x-55
        active=not idle and t>=cue+reaction+delay
        prev=a.hp
        step(s,left=active and a.x>goal+2,right=active and a.x<goal-2)
        if a.hp<prev:hits.append(dict(tick=t+1,before=prev,after=a.hp,x=round(a.x,1)))
    return dict(move=move,basis=basis,reaction=reaction,delay=delay,idle=idle,cue=cue,lock=lock,
                impact=impact,x=start,goal=goal,hp_before=hp,hp_after=a.hp,hits=hits)

if __name__=='__main__':
    rows=[]
    for move in CASES:
        rows.append(run(move,'lock',0,0,True))
        for basis in ('first','lock'):
            rows.extend(run(move,basis,r,d,False) for r in (15,24) for d in (0,15,30))
    print([(move,b,sum(not r['hits'] for r in rows if r['move']==move and r['basis']==b and not r['idle'])) for move in CASES for b in ('first','lock')])
    assert all(r['hits'] for r in rows if r['idle']),[r for r in rows if r['idle']]
    (ROOT/'evidence/boss-geometry/stygian-frontal-inputs.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
