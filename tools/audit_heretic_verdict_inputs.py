"""Replay the 24-hit chant and, separately, the failed chant's full-width impact."""
import json
from audit_boss_reaction_routes import C,L,LEVELS,ROOT,step

def start(trial):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[143]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'sumeru-hub')
    C.enterStoryNode(s,'sumeru-heretic-lattice')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    a.x,a.y,a.ground,a.inv=270,480,True,0
    s.actors[2].hp=0
    w.form,w.rest,w.firstTrial=2,0,True
    step(s)
    assert w.cast.key=='WH13'
    if not trial:
        # Use the actual timeout transition while omitting the long preceding chant.
        w.cast.t=w.cast.move.total-1
        step(s)
        assert w.cast.key=='WH18'
    return s,w,a

def chant(reaction,delay,idle):
    s,w,a=start(True)
    c=w.cast
    opened=None
    hp=a.hp
    for t in range(1800):
        if w.cast.key!='WH13':break
        if c.brokenAt and opened is None:opened=c.t
        acting=not idle and t>=60+reaction+delay
        dest=a.x
        if acting:
            target=w.primary if c.brokenAt else min(w.anchors.values(),key=lambda e:abs(a.x-e.x))
            # Face the target as a normal attack requires. Re-enter range after a wall push.
            side=-1 if a.x<target.x else 1
            dest=target.x+side*40
        left=acting and a.x>dest+2
        right=acting and a.x<dest-2
        if acting and abs(a.x-dest)<=2 and a.dir!=(-side):
            left,right=side==1,side==-1
        step(s,left=left,right=right,attack=acting and abs(a.x-target.x)<83)
    return dict(reaction=reaction,delay=delay,idle=idle,opened=opened,
       remaining=c.chant,next_card=w.cast.key,hp_before=hp,hp_after=a.hp)

def shock(reaction,delay,policy):
    s,w,a=start(False)
    hp=a.hp
    card=w.cast
    start_warning=card.move.windows[1][1]-85
    # Hitting normal dodge close to impact is allowed once reaction+delay has elapsed.
    due=max(start_warning+reaction+delay,174+(delay if policy=='raw_dodge' else 0))
    for t in range(190):
        if t==due and policy!='idle':C.action(s,'dodge' if policy=='raw_dodge' else policy)
        step(s,jump=policy=='jump' and t>=due)
    return dict(reaction=reaction,delay=delay,policy=policy,warning=start_warning,
                impact=card.move.windows[1][1],command=None if policy=='idle' else due,
                hp_before=hp,hp_after=a.hp)

if __name__=='__main__':
    matrix=[(r,d) for r in (15,24) for d in (0,15,30)]
    rows=[chant(0,0,True),*(chant(r,d,False) for r,d in matrix)]
    later=[shock(0,0,'idle'),*(shock(r,d,p) for p in ('jump','dodge','raw_dodge') for r,d in matrix)]
    print([(r['remaining'],r['next_card'],r['opened'],r['hp_after']) for r in rows],[(r['policy'],r['hp_after']) for r in later])
    assert later[0]['hp_before']-later[0]['hp_after']==125
    (ROOT/'evidence/boss-geometry/heretic-verdict-inputs.json').write_text(
        json.dumps(dict(chant=rows,impact=later),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
