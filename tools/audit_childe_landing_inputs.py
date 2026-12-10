"""Replay the two 26-damage Childe landing attacks from the tracked player's position."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(key,reaction,delay,idle,early):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[27]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor')
    C.enterStoryNode(s,'childe-golden-house-arena')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    s.actors[2].hp=0
    w.form=1 if key=='WC05' else 2
    w.index=list(spec.orders[w.form].values()).index(key)+1
    w.rest=0
    w.marks[s]='hydro' if key=='WC05' else 'electro'
    a.x,a.y,a.ground,a.inv=280,480,True,0
    step(s)
    c=w.cast
    assert c.id==key
    lock=c.move.locks[1]
    hp=a.hp
    events=[]
    # The mark on the active player already specifies a lamp before the landing locks.
    cue=0 if early else lock
    if early:
        assert C.frame(s,'rect','standard').weeklyBoss.cleanseSide=='left'
    for t in range(230):
        if c.tick!=t:break
        before=a.hp
        acting=not idle and t>=cue+reaction+delay
        step(s,left=acting and a.x>23)
        if a.hp<before:events.append(dict(tick=t+1,before=before,after=a.hp,x=round(a.x,1)))
    return dict(card=key,idle=idle,reaction=reaction,delay=delay,cue=cue,lock=lock,
                early_lamp=early,cancelled=bool(c.cancelled),cleansed=c.cleansed,
                hp_before=hp,hp_after=a.hp,damage=events)

if __name__=='__main__':
    rows=[]
    for key in ('WC05','WC10'):
        rows.append(run(key,0,0,True,False))
        for early in ([False,True] if key=='WC10' else [False]):
            rows.extend(run(key,r,d,False,early) for r in (15,24) for d in (0,15,30))
    assert all(r['hp_before']>r['hp_after'] for r in rows if r['idle'])
    print([(r['card'],r['early_lamp'],r['hp_after'],r['cancelled']) for r in rows])
    (ROOT/'evidence/boss-geometry/childe-landing-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
