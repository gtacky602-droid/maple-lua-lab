"""Separate Dvalin's WD05 zone burn from the inter-platform fall using real walking and jump input."""
import json
from audit_boss_reaction_routes import C,L,LEVELS,ROOT,step


SPEC=next(v for v in json.loads((ROOT/'content/weekly-boss-spawns.json').read_bytes())['weeklyBosses'] if v['controller']=='dvalin')

def run(start,reaction,delay,route):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[19]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'mond-town')
    C.action(s,'story_accept:dvalin-weekly-commission')
    C.enterStoryNode(s,'dvalin-sky-arena')
    w=s.weeklySlots['boss-29010101']
    a=s.actors[1]
    s.actors[2].hp=0
    w.phase='combat'
    w.cast=L.table(move=L.table_from(SPEC['moves']['WD05']),tick=0,seen=L.table_from([{}, {}, {}],recursive=True),bolts=L.table(),dir=1)
    a.x,a.y,a.vy,a.ground=start,480,0,True
    jumps=[]
    hits=[]
    marks=[]
    for t in range(240):
        keys={}
        if t==60:
            frame=C.frame(s,'rect','standard')
            marks=[d.text for d in frame.draws.values() if d.text=='SAFE']
            assert marks and w.cast.zone
            # Anchor the route to the first displayed SAFE labels; don't follow the next card.
            safe=SPEC['platforms'][1 if w.cast.zone==1 else 0]
            dest=safe['x']+safe['w']/2
        if route!='stay' and t>=60+reaction+delay:
            direction=1 if a.x<dest-5 else -1 if a.x>dest+5 else 0
            jumping=False
            if direction and route=='jump' and a.ground:
                for p in SPEC['platforms']:
                    edge=p['x']+(p['w'] if direction>0 else 0)
                    if p['x']<=a.x<=p['x']+p['w'] and abs(a.x-edge)<55 and (dest-edge)*direction>25:
                        C.action(s,'jump')
                        jumps.append(t)
                        jumping=True
                        break
            keys=dict(left=direction<0,right=direction>0,jump=jumping or not a.ground)
        hp,falls=a.hp,w.falls
        step(s,**keys)
        if a.hp<hp:
            hits.append(dict(tick=t+1,loss=hp-a.hp,kind='fall' if w.falls>falls else 'floor' if w.hazard and w.hazard.hits[a.id] else 'other',x=round(a.x,1)))
    return dict(start=start,reaction=reaction,latency=delay,route=route,safe_labels=len(marks),cue=60,floor_activation=180,hits=hits,jumps=jumps,falls=w.falls)
if __name__=='__main__':
    rows=[run(start,r,d,route) for start in (132,436,740) for route,r,d in [
        ('stay',0,0),*((route,r,d) for route in ('walk','jump') for r in (15,24) for d in (0,15,30))]]
    for x in (132,436,740):
        print(x,[(k,sum(not v['hits'] for v in rows if v['start']==x and v['route']==k)) for k in ('walk','jump')],next(v['hits'] for v in rows if v['start']==x and v['route']=='stay'))
    (ROOT/'evidence/boss-geometry/dvalin-floor-inputs.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
