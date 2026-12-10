"""Replay the extreme RN04 frontal shock using only walk input from the floor."""
import json
from audit_ronova_verdicts import ROOT,advance,core,encounter,fixed_card,view

def run(offset,basis,reaction,latency,idle=False,route='cross'):
    boss_x=encounter['arena']['bossX']
    s,c,a=fixed_card('RN04',boss_x-offset)
    lock=c.data.lock_ticks[1]
    first,last,_=c.data.active_windows[1].values()
    cue=0 if basis=='first' else lock
    goal=boss_x+55 if route=='cross' else encounter['arena']['left']+8
    hp=a.hp
    hits=[]
    snapshots=[]
    for tick in range(last+1):
        if tick in (0,lock,first):
            f=view(s)
            snapshots.append(dict(tick=tick,hint=f.hint,direction=c.dir))
        before=a.hp
        active=not idle and tick>=cue+reaction+latency
        if route=='dodge' and tick==max(cue+reaction+latency,first-5):
            core.action(s,'dodge')
        advance(s,left=active and a.x>goal+2,right=active and a.x<goal-2)
        if a.hp<before:hits.append(dict(tick=tick+1,damage=before-a.hp,x=round(a.x,1)))
    return dict(move='RN04',mode='extreme',route=route,offset=offset,basis=basis,reaction=reaction,latency=latency,
                cue=cue,lock=lock,active=[first,last],idle=idle,cast_damage=c.damage,
                hits=hits,hp_before=hp,hp_after=a.hp,snapshots=snapshots)

if __name__=='__main__':
    rows=[run(offset,b,r,d,idle) for offset in (80,176) for b,r,d,idle in [
        ('first',0,0,True),*((b,r,d,False) for b in ('first','lock') for r in (15,24) for d in (0,15,30))]]
    assert all(row['cast_damage']==58 for row in rows)
    assert all(row['hits'] for row in rows if row['idle'])
    for offset in (80,176):
        print(offset,[sum(not row['hits'] for row in rows if row['offset']==offset and row['basis']==b and not row['idle']) for b in ('first','lock')])
    (ROOT/'evidence/boss-geometry/ronova-shock-extreme-inputs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
