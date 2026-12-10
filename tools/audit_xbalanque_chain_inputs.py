"""Measure all three compound chains in the same close starting position."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(variant,reaction,delay,basis,idle):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[111]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'natlan-hub');C.action(s,'story_accept:stygian-xbalanque-commission')
    C.enterStoryNode(s,'natlan-solar-court');C.action(s,'stygian_start:xbalanque:normal:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    w.stage,w.rest,w.ordinary=3,0,0
    for k in w.spec.moves.keys():w.solo[k]=True
    w.index=list(w.rules.p3Order.values()).index('XB07:'+variant)+1
    a.x,a.y,a.ground,a.inv=w.boss.x-72,480,True,0
    while not w.cast:step(s)
    c=w.cast
    assert c.key=='XB07' and c.variant==variant
    hp=a.hp
    shots=[]
    cues=[]
    target=a.x
    due=None
    for t in range(c.total-1):
        child=c.child
        at=child.data.locks[1] if basis=='lock' else 0
        if child.t==at:
            cues.append(dict(child=child.key,at=t))
            due=t+reaction+delay
            # Leave the lane horizontally on the player's current side.
            dest=52 if a.x<=w.boss.x else 908
        if not idle and t==due:target=dest
        prev=a.hp
        step(s,left=a.x>target+2,right=a.x<target-2)
        if a.hp<prev:shots.append(dict(tick=t+1,move=child.key,damage=prev-a.hp))
    return dict(variant=variant,basis=basis,reaction=reaction,delay=delay,idle=idle,
                cues=cues,hit=shots,hp_before=hp,hp_after=a.hp)

if __name__=='__main__':
    rows=[run(v,r,d,b,idle) for v in 'ABC' for r,d,b,idle in
        [(0,0,'lock',True),*((r,d,b,False) for b in ('first','lock') for r in (15,24) for d in (0,15,30))]]
    assert all(r['hit'] for r in rows if r['idle'])
    print([(v,b,sum(not r['hit'] for r in rows if r['variant']==v and r['basis']==b and not r['idle'])) for v in 'ABC' for b in ('first','lock')])
    (ROOT/'evidence/boss-geometry/xbalanque-chain-inputs.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
