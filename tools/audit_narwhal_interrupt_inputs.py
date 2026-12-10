"""Replay the two Narwhal object interruptions through the normal solo controls."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(key,reaction,delay,idle):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[83]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'fontaine-hub')
    C.enterStoryNode(s,'narwhal-star-sea')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    s.actors[2].hp=0
    if key=='WV11':
        w.h,w.queued=100,True
        hp_at_entry=a.hp
        transition=[]
        for tick in range(181):
            before=s.story.node
            step(s)
            assert a.hp==hp_at_entry
            if s.story.node!=before:transition.append(dict(tick=tick,hp=a.hp,node=s.story.node))
        assert w.stage=='inner' and transition==[dict(tick=96,hp=hp_at_entry,node='narwhal-inner-echo')]
    order=spec.innerOrder if key=='WV11' else spec.outerOrder
    w['innerIndex' if key=='WV11' else 'outerIndex']=list(order.values()).index(key)+1
    w.rest=0
    a.x,a.y,a.vy,a.ground=420,480,0,True
    step(s)
    c=w.cast
    assert c.key==key
    ready=None
    hp=a.hp
    seen=[]
    for t in range(700):
        if w.cast!=c and (not w.cast or w.cast.key!=key):break
        if w.special and ready is None:
            obj=C.frame(s,'rect','standard').weeklyBoss.narwhal.object
            assert obj and obj.x==w.special.x
            ready=t
            x=obj.x
        acting=not idle and ready is not None and t>=ready+reaction+delay
        dest=x-42 if acting else a.x
        step(s,right=acting and a.x<dest-2,left=acting and a.x>dest+2,attack=acting and abs(a.x-dest)<45)
        if w.special and (not seen or seen[-1][1]!=w.special.hp):seen.append([t+1,w.special.hp])
    found=any(e.kind in ('narwhal:WV05:broken','narwhal:WV13:kernel-loss') for e in s.events.values())
    next_move=w.cast.key if w.cast else None
    return dict(card=key,first_object=ready,reaction=reaction,delay=delay,idle=idle,
                hp_before=hp,hp_after=a.hp,interrupted=found,object_hp=seen,next_card=next_move,
                swallow_transfer=transition if key=='WV11' else None)

if __name__=='__main__':
    samples=[(0,0,True),*((r,d,False) for r in (15,24) for d in (0,15,30))]
    rows=[run(key,*sample) for key in ('WV05','WV11') for sample in samples]
    assert all(row['first_object']==60 and row['interrupted']!=row['idle'] for row in rows),rows
    (ROOT/'evidence/boss-geometry/narwhal-interrupt-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print([(row['card'],row['interrupted'],row['hp_after'],row['object_hp'][-1:]) for row in rows])
