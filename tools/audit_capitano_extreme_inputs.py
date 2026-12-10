"""Extreme CP03 and CP08, from 80 pixels in front of the attacker."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(move,basis,reaction,latency,idle=False,route='cross'):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[194]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'snezhnaya-hub')
    C.action(s,'story_accept:stygian-capitano-commission')
    C.enterStoryNode(s,'sne-stygian-frost-court')
    C.action(s,'stygian_start:capitano:extreme:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    w.stage=1 if move=='CP03' else 2
    order=w.spec.p1Order if w.stage==1 else w.rules.p2Order
    w.index=list(order.values()).index(move)+1
    a.x,a.y,a.ground,a.inv=w.boss.x-80,480,True,0
    goal=w.boss.x+55 if route=='cross' else w.spec.arena.left+8
    while not w.cast:step(s)
    c=w.cast
    assert c.key==move
    lock=c.data.lock
    cue=0 if basis=='first' else lock
    first,last=c.data.windows[1].values()
    hp=a.hp
    hits=[]
    snapshots=[]
    for t in range(last+1):
        if t in (0,lock,first):
            f=C.frame(s,'rect','standard').endgameRun
            snapshots.append(dict(tick=t,hint=f.hint,landing=c.land,direction=c.dir))
        before=a.hp
        walk=not idle and t>=cue+reaction+latency
        step(s,right=walk and a.x<goal-2,left=walk and a.x>goal+2)
        if a.hp<before:hits.append(dict(tick=t+1,damage=before-a.hp,x=round(a.x,1)))
    return dict(move=move,mode='extreme',route=route,basis=basis,reaction=reaction,latency=latency,
                cue=cue,lock=lock,active=[first,last],idle=idle,cast_damage=c.damage,
                hits=hits,hp_before=hp,hp_after=a.hp,snapshots=snapshots)

if __name__=='__main__':
    rows=[run(move,b,r,d,idle) for move in ('CP03','CP08') for b,r,d,idle in [
        ('first',0,0,True),*((b,r,d,False) for b in ('first','lock') for r in (15,24) for d in (0,15,30))]]
    rows.extend(run('CP08',b,r,d,False,'retreat') for b in ('first','lock') for r in (15,24) for d in (0,15,30))
    assert all(row['cast_damage']==55 for row in rows)
    assert all(row['hits'] for row in rows if row['idle'])
    for move in ('CP03','CP08'):
        print(move,[sum(not row['hits'] for row in rows if row['move']==move and row['basis']==b and row['route']=='cross' and not row['idle']) for b in ('first','lock')])
    (ROOT/'evidence/boss-geometry/capitano-extreme-inputs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
