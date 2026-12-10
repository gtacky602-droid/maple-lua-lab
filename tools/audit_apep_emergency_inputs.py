"""Apep's defense burst and four late pulses under delayed player controls."""
import json
from audit_boss_reaction_routes import C,L,LEVELS,ROOT,step

def arena():
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[67]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'sumeru-hub')
    C.enterStoryNode(s,'apep-oasis-heart-arena')
    s.actors[2].hp=0
    w,spec=C.currentWeeklyBoss(s)
    return s,w,spec,s.actors[1]

def wave(reaction,delay,upper,idle):
    s,w,spec,a=arena()
    # Position the fixture before the authored phase switch; subsequent movements only use inputs.
    w.stage,w.normal,w.rest='prime',spec.dome.normalBetween,0
    w.clock=spec.dome.repeatAfter
    w.lastDome=0
    a.x,a.y,a.ground=(225,355,True) if upper else (300,480,True)
    step(s)
    assert w.stage=='shelter'
    hp=a.hp
    contacts=[]
    for t in range(620):
        if t==spec.dome.opens:
            v=C.frame(s,'rect','standard').weeklyBoss.apep
            assert v.domes[1].open
            target=v.domes[v.domeCue.index].x
        acting=not idle and t>=spec.dome.opens+reaction+delay
        if acting and a.ground and a.y<480:C.action(s,'drop')
        step(s,left=acting and a.x>target+2,right=acting and a.x<target-2)
        for e in reversed(list(s.events.values())):
            if e.actor==1 and e.kind in ('apep:WP17:protected','apep:WP17:hit') and e.value==len(contacts)+1:
                contacts.append(dict(group=e.value,tick=t+1,result=e.kind,hp=a.hp))
                break
        if len(contacts)==4:break
    assert len(contacts)==4,contacts
    return dict(card='WP17',upper=upper,idle=idle,reaction=reaction,delay=delay,
                opened=spec.dome.opens,hp_before=hp,hp_after=a.hp,contacts=contacts)

def burst(reaction,delay,idle):
    s,w,spec,a=arena()
    # Reach the defense phase via the actual transition. Seed only one burst unit to isolate its blast.
    a.x,a.y,a.dir,a.atk=w.primary.x-34,480,1,10000
    assert C.attack(s,a,'normal')
    for _ in range(spec.moves.WP05.total):step(s)
    d=w.defense
    d.queue=L.table_from([{'roles':['burst'],'due':d.t+1,'index':1}],recursive=True)
    d.waves=L.table_from([True,True,True])
    step(s)
    e=d.units[1]
    e.x=455
    a.x,a.y,a.ground=480,480,True
    for _ in range(500):
        if e.cast:break
        step(s)
    assert e.cast.key=='WP12'
    hp=a.hp
    locked=e.cast.move.locks[1]
    hit=e.cast.move.windows[1][1]
    for t in range(hit):
        step(s,right=not idle and t>=locked+reaction+delay)
    assert any(e.kind=='apep:WP06:heart' for e in s.events.values())
    return dict(card='WP12',idle=idle,reaction=reaction,delay=delay,lock=locked,
                hit=hit,hp_before=hp,hp_after=a.hp,actor_x=round(a.x,1),heart_hit=True)

if __name__=='__main__':
    args=[(0,0,True),*((r,d,False) for r in (15,24) for d in (0,15,30))]
    results=[wave(r,d,u,idle) for u in (False,True) for r,d,idle in args]
    results.extend(burst(r,d,idle) for r,d,idle in args)
    assert all((row['hp_after']<row['hp_before'])==row['idle'] for row in results),results
    (ROOT/'evidence/boss-geometry/apep-emergency-inputs.json').write_text(
        json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print([(row['card'],row['hp_after']) for row in results])
