"""Reach the frost switches and lure the king through the queen with normal solo controls."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(reaction,delay,idle,key='WT17'):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[111]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'mond-town')
    C.enterStoryNode(s,'mond-gate-chess-court')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    s.actors[2].hp=0
    a.x,a.y,a.ground,a.inv=200,480,True,0
    w.king.hp,w.queen.hp,w.stage,w.rest,w.cast=100,100,'royal',0,None
    w.index=list(spec.royalOrder.values()).index(key)+1
    step(s)
    c=w.cast
    assert c.key==key and C.frame(s,'rect','standard').weeklyBoss.gate.canFrost
    hp=a.hp
    freeze=[]
    charge_at=None
    hit=[]
    for t in range(c.move.failure_window[2]+1):
        active=not idle and t>=reaction+delay
        left=right=held=jump=False
        if active and c.freeze<100:
            left=a.x>86
            held=not left and c.t>=c.ready and not (c.freeze==50 and c.t==freeze[0][0])
        elif active and c.run:
            if charge_at is None:
                view=C.frame(s,'rect','standard').weeklyBoss.gate
                assert view.run.lockIn==210 and view.lure<=690
                charge_at=t
            # The visible lure requests crossing the left edge of the target field.
            # Apply the same human reaction and input delay to this second prompt.
            right=t>=charge_at+reaction+delay and a.x<690
            jump=charge_at+246<=t<=charge_at+290
            if jump and a.ground:C.action(s,'jump')
        prev,hprev=c.freeze,a.hp
        step(s,left=left,right=right,interact=held,jump=jump)
        if a.hp<hprev:hit.append(dict(tick=t+1,before=hprev,after=a.hp))
        if c.freeze!=prev:freeze.append([t+1,c.freeze])
        if w.cast.key=='WT18':break
    return dict(reaction=reaction,delay=delay,idle=idle,freeze=freeze,charge=charge_at,
        collision=w.cast.key=='WT18',result_tick=t+1,hp_before=hp,hp_after=a.hp,damage=hit)

if __name__=='__main__':
    rows=[run(0,0,True),*(run(r,d,False) for r in (15,24) for d in (0,15,30))]
    early=[run(0,0,True,'WT16'),*(run(r,d,False,'WT16') for r in (15,24) for d in (0,15,30))]
    assert early[0]['hp_after']==50 and all(r['collision'] and r['hp_after']==140 for r in early[1:])
    (ROOT/'evidence/boss-geometry/gate-wt16-inputs.json').write_text(json.dumps(early,indent=2)+'\n',encoding='utf8')
    print([(r['collision'],r['freeze'],r['hp_after'],r['damage']) for r in rows])
    assert rows[0]['hp_before']-rows[0]['hp_after']==90
    assert all(r['collision'] and r['hp_before']==r['hp_after'] for r in rows[1:])
    (ROOT/'evidence/boss-geometry/gate-tsunami-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
