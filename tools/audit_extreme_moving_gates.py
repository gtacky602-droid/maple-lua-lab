"""Follow actual safe-gate displays after delayed inputs using ordinary hero movement."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(move,start,reaction,delay,idle=False,timed=False):
    g=move=='RN07'
    boss,level,hub,arena=('ronova',200,'snezhnaya-hub','sne-stygian-last-gate') if g else (
        'wanderer',157,'sumeru-hub','sumeru-stygian-windcourt')
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[level-1]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,hub)
    C.action(s,'story_accept:stygian-'+boss+'-commission')
    C.enterStoryNode(s,arena)
    C.action(s,'stygian_start:'+boss+':extreme:troupe')
    w=s.endgameRun
    a=s.actors[1]
    s.actors[2].hp=0
    w.stage=3
    if g:w.index=list(w.orders[3].values()).index(move)+1
    a.x,a.y,a.ground,a.inv=start,480,True,0
    for _ in range(600):
        if w.cast:break
        step(s)
    c=w.cast
    assert c.key==move
    hp=a.hp
    hits=[]
    goals=[]
    samples={}
    gate_start=0 if g else 438
    # Initial floor gust and narrow gate are tested separately; leave the optional marks alone.
    goal=a.x
    hops=[]
    for t in range(252 if g else 575):
        if t==gate_start or g and t in (24,72,132,192):
            f=C.frame(s,'rect','standard').endgameRun
            assert f.safe
            goals.append(dict(tick=t,hint=f.hint,x=f.safe.x))
            samples[t+reaction+delay]=f.safe.x
        if t in samples:goal=samples[t]
        hop=not g and not idle and t==(max(50,reaction+delay) if timed else reaction+delay)
        if hop:
            C.action(s,'jump')
            hops.append(t)
        before=a.hp
        step(s,left=not idle and a.x>goal+2,right=not idle and a.x<goal-2,jump=not g and not idle and (hop or not a.ground))
        if a.hp<before:hits.append(dict(tick=t+1,damage=before-a.hp,x=round(a.x,1),y=round(a.y,1)))
    return dict(move=move,start=start,reaction=reaction,latency=delay,idle=idle,timed=timed,hits=hits,
                hp_before=hp,hp_after=a.hp,goals=goals,jumps=hops)

if __name__=='__main__':
    rows=[run(m,x,r,d,i) for m,positions in [('RN07',(48,480,912)),('WD06',(62,350,895))]
          for x in positions for r,d,i in [(0,0,True),*((r,d,False) for r in (15,24) for d in (0,15,30))]]
    rows.extend(run('WD06',x,r,d,timed=True) for x in (62,350,895) for r in (15,24) for d in (0,15,30))
    for move in ('RN07','WD06'):
        sample=[v for v in rows if v['move']==move and not v['idle']]
        print(move,len(sample),sum(not v['hits'] for v in sample),sum(not any(h['tick']>=438 for h in v['hits']) for v in sample))
    (ROOT/'evidence/boss-geometry/extreme-moving-gates.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
