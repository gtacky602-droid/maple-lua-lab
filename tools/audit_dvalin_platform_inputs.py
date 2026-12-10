"""Measure escaping the marked platform with normal movement and a held jump."""
import json
from audit_boss_reaction_routes import C,L,LEVELS,ROOT,step

def run(key,reaction,delay,idle,learned_jump):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[19]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'mond-town')
    C.action(s,'story_accept:dvalin-weekly-commission')
    C.enterStoryNode(s,'dvalin-sky-arena')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    a.x,a.y,a.vy,a.ground=436,480,0,True
    a.inv=0
    s.actors[2].hp=0
    w.phase='combat'
    w.cast=L.table(move=spec.moves[key],tick=0,seen=L.table_from([{}, {}, {}],recursive=True),bolts=L.table(),dir=1)
    c=w.cast
    lock=c.move.lock
    hp=a.hp
    last=195 if key=='WD06' else 125
    events=[]
    target=None
    for t in range(last):
        before=a.hp
        if t==lock:
            cue=C.frame(s,'rect','standard').weeklyBoss.attack
            assert cue.zone==2 and cue.left<=a.x<=cue.right
            target=spec.platforms[1].x+spec.platforms[1].w-36
        acting=not idle and target is not None and t>=lock+reaction+delay
        # Try jumping on the first opportunity (expert), or use the same jump at the ledge (ordinary).
        jump=acting and ((learned_jump and t<=lock+reaction+delay+26) or target+36<a.x<344)
        if jump and a.ground:C.action(s,'jump')
        step(s,left=acting and a.x>target+1,jump=jump)
        if a.hp<before:events.append(dict(tick=t+1,before=before,after=a.hp,x=round(a.x,1),feet=round(a.y,1)))
    return dict(card=key,reaction=reaction,delay=delay,idle=idle,early_jump=learned_jump,
                lock=lock,start=436,hp_before=hp,hp_after=a.hp,events=events,end_x=round(a.x,1),end_y=round(a.y,1))

if __name__=='__main__':
    samples=[(0,0,True,False),*((r,d,False,early) for early in (False,True) for r in (15,24) for d in (0,15,30))]
    rows=[run(key,*sample) for key in ('WD06','WD01') for sample in samples]
    assert all(r['hp_after']<r['hp_before'] for r in rows if r['idle'])
    print([(r['card'],r['early_jump'],r['hp_after'],r['end_x'],r['end_y']) for r in rows])
    (ROOT/'evidence/boss-geometry/dvalin-platform-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
