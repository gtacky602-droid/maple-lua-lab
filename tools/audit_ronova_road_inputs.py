"""Follow the active road point in order with normal jump/drop/walk input."""
import json
from audit_ronova_verdicts import ROOT,core,advance,view,lane
from experience import LEVELS

def run(start,reaction,delay,idle):
    s=core.new(12)
    core.action(s,'story_start')
    core.grantExp(s,LEVELS[163]['maple_reference_total_exp_to_reach'],'quest')
    core.enterStoryNode(s,'snezhnaya-hub');core.action(s,'story_accept:stygian-ronova-commission')
    core.enterStoryNode(s,'sne-stygian-last-gate');core.action(s,'stygian_start:ronova:normal:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    a.x,a.y,a.ground,a.inv=start,480,True,0
    w.phase,w.rest,w.protected,w.stage='ready',0,0,3
    w.index=next(i for i,k in w.orders[3].items() if k=='RN12')
    advance(s)
    c=w.cast
    assert c.key=='RN12'
    marker=None
    cues=[]
    hits=[]
    for t in range(760):
        if c.arrived:break
        if w.cast and w.cast.key!='RN12':break
        if t>=30 and marker!=c.passed and c.passed<4:
            v=view(s)
            assert v.road and v.road.passed==c.passed
            marker=c.passed
            x,y=v.road.x,v.road.y
            cues.append(t)
            due=t+reaction+delay
        move=not idle and marker is not None and t>=due
        jump=move and y<400 and abs(a.x-x)<110 and a.y>375
        if jump and a.ground:core.action(s,'jump')
        if move and y>400 and a.y<400 and a.ground:core.action(s,'drop')
        hp=a.hp
        advance(s,left=move and a.x>x+2,right=move and a.x<x-2,jump=jump)
        if a.hp<hp:hits.append(dict(tick=t+1,delta=hp-a.hp))
    return dict(start=start,idle=idle,reaction=reaction,delay=delay,markers=cues,ended=c.t,
                reached=bool(c.arrived),damage=hits,hp=a.hp)

if __name__=='__main__':
    rows=[run(x,r,d,idle) for x in (48,480,912) for r,d,idle in
          [(0,0,True),*((r,d,False) for r in (15,24) for d in (0,15,30))]]
    print([(x,sum(v['reached'] for v in rows if v['start']==x),next(v['damage'] for v in rows if v['start']==x and v['idle'])) for x in (48,480,912)])
    assert all(v['damage'] for v in rows if v['idle'])
    (ROOT/'evidence/boss-geometry/ronova-road-inputs.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
