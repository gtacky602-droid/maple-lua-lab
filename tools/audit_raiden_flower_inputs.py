"""Replay the defense against the weekly Raiden slash using normal solo inputs."""
import json
from audit_boss_reaction_routes import C, LEVELS, ROOT, step

def run(reaction, latency, idle=False, upper=False, mirror=False):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[47]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'inazuma-town')
    C.enterStoryNode(s,'raiden-thunder-echo-arena')
    r,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    a.x,a.y,a.vy,a.ground=(250,355,0,True) if upper else (420,480,0,True)
    if mirror: a.x=960-a.x
    s.actors[2].hp=0
    r.omen=spec.omen.max
    for _ in range(spec.moves.WR09.total+2): step(s)
    assert r.stage=='armored'
    r.rest,r.sinceFlower=0,spec.armor.firstFlowerAfter
    step(s)
    assert r.cast.id=='WR14'
    first_ready=None
    charges=[]
    start_hp=a.hp
    for _ in range(850):
        c=r.cast
        assert c.id in ('WR14','WR15')
        if c.id=='WR14' and c.opened and first_ready is None:
            view=C.frame(s,'rect','standard').weeklyBoss.flower
            assert view.ready
            first_ready=c.t
            target=view.x
        acting=not idle and first_ready is not None and (c.id=='WR15' or c.t>=first_ready+reaction+latency)
        # Approach from the right; stop within reach facing left. The same position
        # is inside the visible dome once five ordinary hits have charged the flower.
        if acting and a.ground and a.y<480:
            C.action(s,'drop')
        step(s,left=acting and not mirror and a.x>target+36,
             right=acting and mirror and a.x<target-36,
             attack=acting and c.id=='WR14' and abs(a.x-target)<=75)
        if c.id=='WR14' and c.charges and (not charges or charges[-1]['charge']!=c.charges):
            charges.append(dict(charge=c.charges,card_tick=c.t,x=round(a.x,1)))
        if c.id=='WR15' and c.t==60:
            result=C.frame(s,'rect','standard').weeklyBoss.flower.slashResult
            if not result:
                protected=any(e.kind=='raiden:WR15:protected' for e in s.events.values())
                result='protected' if protected and a.hp==start_hp else 'hit' if a.hp<start_hp else 'unobserved'
            return dict(reaction=reaction,input_delay=latency,idle=idle,upper=upper,flower_ready=first_ready,
                        charges=charges,slash_tick=60,actor_x=a.x,hp_before=start_hp,hp_after=a.hp,result=result)
    raise AssertionError('Missing weekly slash verdict')

if __name__=='__main__':
    results=[run(r,l,idle,upper) for upper in (False,True)
             for r,l,idle in [(0,0,True),*((r,l,False) for r in (15,24) for l in (0,15,30))]]
    assert all(row['result']==('hit' if row['idle'] else 'protected') for row in results),results
    (ROOT/'evidence/boss-geometry/raiden-flower-inputs.json').write_text(
        json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print([(v['result'],v['hp_after'],v['charges'][-1:] ) for v in results])
