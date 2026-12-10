"""Primal Fire's three seals and the unsealed catastrophe under delayed solo input."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(reaction,delay,idle,jump_waves=False):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[103]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'natlan-hub')
    C.enterStoryNode(s,'primal-fire-sundered-forge')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    a.x,a.y,a.ground,a.inv=130,480,True,0
    s.actors[2].hp=0
    w.form,w.rest,w.cast=2,0,None
    w.index=list(spec.second.values()).index('WG14')+1
    step(s)
    c=w.cast
    assert c.key=='WG14'
    hp=a.hp
    hits=[]
    snapshot=[]
    result=None
    for t in range(1350):
        action=not idle and t>=spec.gate.opens+reaction+delay and c.key=='WG14'
        dest=a.x
        if action:
            target=next((o for o in w.objects.values() if o.hp>0),None)
            if target:dest=target.x-40
        before=a.hp
        jump=action and jump_waves and any(at-26<=t<at+6 for at in (300,660,960))
        if jump and a.ground:C.action(s,'jump')
        step(s,left=a.x>dest+2,right=a.x<dest-2,jump=jump,attack=action and abs(a.x-dest)<38)
        if a.hp<before:hits.append(dict(tick=t+1,before=before,after=a.hp,card=w.cast.key))
        if t+1==spec.gate.opens:
            assert len(C.frame(s,'rect','standard').weeklyBoss.primal.objects)==3
        n=sum(o.hp for o in w.objects.values())
        if w.cast and w.cast.key=='WG14' and (not snapshot or n!=snapshot[-1][1]):snapshot.append([t+1,n])
        if a.hp<=0:
            result='downed';break
        if w.cast and w.cast.key=='WG17':
            result='seals_broken';break
        if w.cast and w.cast.key=='WG15' and w.cast.t>=192:
            result='catastrophe';break
    return dict(reaction=reaction,delay=delay,idle=idle,first_visible=spec.gate.opens,
result=result,completed=t+1,jump_waves=jump_waves,hp_before=hp,hp_after=a.hp,damage=hits,seals=snapshot)

if __name__=='__main__':
    rows=[run(0,0,True),*(run(r,d,False,jump) for jump in (False,True) for r in (15,24) for d in (0,15,30))]
    assert rows[0]['result']=='downed' and all(row['result']=='seals_broken' for row in rows[1:])
    print([(v['result'],v['hp_after'],v['seals'][-1],v['damage']) for v in rows])
    (ROOT/'evidence/boss-geometry/primal-catastrophe-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
