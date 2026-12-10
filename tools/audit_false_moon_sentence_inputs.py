"""Replay both rules and WM12 after a real violation, from the first ring or later lock."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(key,basis,reaction,delay,policy):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[131]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'nod-town');C.enterStoryNode(s,'nod-false-moon-court')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    a.x,a.y,a.dir,a.ground,a.inv=420,480,1,True,0
    s.actors[2].hp=0
    w.cast,w.rest=None,0
    w.index=list(spec.order.values()).index(key)+1
    step(s)
    c=w.cast
    assert c.key==key
    hp=a.hp
    cue=0 if basis=='rule' else 420 if basis=='first_ring' else 456
    sign=-1 if c.ruleTarget and c.ruleTarget>a.x else 1
    damage=[]
    for t in range(490):
        left=right=jump=False
        if basis=='rule':
            if key=='WM10' and t==cue+reaction+delay:
                v=C.frame(s,'rect','standard').weeklyBoss.falseMoon.rule
                left,right=v.away=='left',v.away=='right'
        else:
            # Violate the rule on purpose using ordinary held input at its start.
            if t in (120,121):
                if key=='WM09':right=True
                else:left,right=sign==1,sign==-1
            if policy!='idle' and t>=cue+reaction+delay:
                right=policy=='walk' and a.x<780
                jump=policy=='jump'
                if jump and a.ground:C.action(s,'jump')
                if policy=='dodge' and t==max(474,cue+reaction+delay):C.action(s,'dodge')
        prev=a.hp
        step(s,left=left,right=right,jump=jump)
        if a.hp<prev:damage.append(dict(tick=t+1,hp=a.hp,x=a.x,y=a.y))
    record=c.players[s]
    return dict(move=key,basis=basis,reaction=reaction,delay=delay,policy=policy,violation=bool(record.violation),
                ring=420 if record.sentence else None,lock=456 if record.sentence else None,
                damage=damage,hp_before=hp,hp_after=a.hp)

if __name__=='__main__':
    cases=[(r,d) for r in (15,24) for d in (0,15,30)]
    rows=[]
    for key in ('WM09','WM10'):
        rows.extend(run(key,'rule',r,d,'follow') for r,d in cases)
        rows.append(run(key,'first_ring',0,0,'idle'))
        for basis in ('first_ring','fixed'):
            for policy in ('walk','jump','dodge'):
                rows.extend(run(key,basis,r,d,policy) for r,d in cases)
    print([(k,b,p,sum(v['hp_after']==v['hp_before'] for v in rows if (v['move'],v['basis'],v['policy'])==(k,b,p))) for k in ('WM09','WM10') for b,p in [('rule','follow'),('first_ring','idle'),('first_ring','walk'),('first_ring','jump'),('fixed','walk'),('fixed','jump')]])
    assert all(r['violation']==(r['basis']!='rule') for r in rows),[r for r in rows if r['violation']!=(r['basis']!='rule')][:2]
    assert all(r['hp_before']-r['hp_after']==68 for r in rows if r['policy']=='idle')
    (ROOT/'evidence/boss-geometry/false-moon-sentence-inputs.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
