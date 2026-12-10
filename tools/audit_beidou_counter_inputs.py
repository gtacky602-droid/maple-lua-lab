"""Beidou's actual guard, voluntary attack and readable counter under delayed solo input."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(reaction,delay,policy):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[29]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor');C.action(s,'story_accept:stygian-beidou-commission')
    C.enterStoryNode(s,'liyue-stygian-deck');C.action(s,'stygian_start:beidou:normal:troupe')
    w=s.endgameRun
    b=w.boss;a=s.actors[1];s.actors[2].hp=0
    for _ in range(600):
        if b.phase=='guard':break
        step(s)
    assert b.phase=='guard'
    a.x,a.y,a.ground,a.dir,a.inv=b.x-62,480,True,1,0
    hp=a.hp
    if policy!='withhold':
        assert C.attack(s,a,'normal')
    while b.phase=='guard':step(s)
    key='quiet' if policy=='withhold' else 'baited'
    assert b.move.key==key and C.frame(s,'rect','standard').endgameRun.guardReply.kind==key
    lo,hi=b.move.lo,b.move.hi
    dest=lo-26 if a.x-lo<hi-a.x else hi+26
    match=json.loads((ROOT/'content/stygian-matches.json').read_bytes())['matches']['beidou']
    predicted=b.span+match['timing']['impactStart']
    damage=[]
    for t in range(predicted+25):
        active=t>=reaction+delay
        jump=policy=='jump' and t>=max(reaction+delay,predicted-24)
        if jump and a.ground:C.action(s,'jump')
        if policy=='dodge' and t==max(reaction+delay,predicted-6):C.action(s,'dodge')
        walk=policy in ('walk','withhold') and active
        old=a.hp
        step(s,left=walk and a.x>dest+2,right=walk and a.x<dest-2,jump=jump)
        if a.hp<old:damage.append(dict(tick=t+1,before=old,after=a.hp))
    return dict(policy=policy,move=key,hp_before=hp,hp_after=a.hp,reaction=reaction,delay=delay,
                tell_to_impact=predicted,range=[lo,hi],damage=damage)

if __name__=='__main__':
    cases=[(0,0,'idle'),*((r,d,p) for p in ('withhold','walk','jump','dodge') for r in (15,24) for d in (0,15,30))]
    rows=[run(*case) for case in cases]
    assert rows[0]['damage']
    print([(p,sum(not r['damage'] for r in rows if r['policy']==p)) for p in ('withhold','walk','jump','dodge')],rows[0])
    (ROOT/'evidence/boss-geometry/beidou-counter-inputs.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
