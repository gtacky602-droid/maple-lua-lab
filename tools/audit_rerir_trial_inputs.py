"""Walk both Rerir trial paths, jumping to the middle light, under fixed input delays."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(key,reaction,delay,idle):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[123]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'nod-town')
    C.action(s,'story_accept:stygian-rerir-commission')
    C.enterStoryNode(s,'nod-stygian-hunt')
    C.action(s,'stygian_start:rerir:normal:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    w.stage,w.rest,w.normals=2,0,w.spec.trials.normalBetween
    w.trials[1]='queued' if key=='RR09' else 'done'
    if key=='RR13':w.trials[2]='queued'
    a.x,a.y,a.vy,a.ground=480,480,0,True
    while not w.cast:step(s)
    c=w.cast
    assert c.key==key
    path=[]
    hp=[]
    for t in range(1008):
        left=right=jump=False
        if not idle and t>=120+reaction+delay:
            # Move towards the next visible light. Jump only for an elevated light;
            # drop from the upper platform when walking down to the third.
            target=next((p for p in c.pickups.values() if not p.owner),None)
            if target:
                dx=target.x-a.x
                left=dx < -2
                right=dx > 2
                jump=target.y<400 and abs(dx)<100
                if jump and a.ground and a.y>440:C.action(s,'jump')
                if target.y>400 and a.ground and a.y<450:C.action(s,'drop')
        before=a.hp
        step(s,left=left,right=right,jump=jump)
        if a.hp<before:hp.append(dict(tick=t+1,before=before,after=a.hp))
        if c.collected>len(path):
            path.append(dict(tick=t+1,x=round(a.x,1),feet=round(a.y,1)))
    return dict(move=key,reaction=reaction,delay=delay,idle=idle,path_open=120,
                takes=path,damage=hp,protected=bool(c.burst.complete),final_tick=c.t)

if __name__=='__main__':
    samples=[(0,0,True),*((r,d,False) for r in (15,24) for d in (0,15,30))]
    rows=[run(key,*sample) for key in ('RR09','RR13') for sample in samples]
    print([(r['move'],r['protected'],r['takes'],r['damage'][-1:]) for r in rows])
    assert all(r['protected']!=r['idle'] for r in rows),rows
    (ROOT/'evidence/boss-geometry/rerir-trial-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
