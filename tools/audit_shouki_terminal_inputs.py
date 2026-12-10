"""Run the solo pod destruction, terminal aiming and failure pulse without teleporting."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(reaction,delay,idle):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[63]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'sumeru-hub')
    C.enterStoryNode(s,'shouki-godmaking-arena')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    s.actors[2].hp=0
    # Enter the trial using its normal transition from a depleted second-phase shield.
    w.stage,w.shield,w.needTrial='p2',0,True
    a.x,a.y,a.vy,a.ground=45,480,0,True
    step(s)
    assert w.stage=='trial'
    ready=None
    destroyed=[]
    fired=None
    hp=a.hp
    for elapsed in range(spec.trial.deadline+240):
        if w.stage=='trial' and len(w.targets) and ready is None:
            view=C.frame(s,'rect','standard').weeklyBoss.shouki
            assert len(view.targets)==4
            ready=w.stageTick
        command=not idle and ready is not None and elapsed>=ready+reaction+delay
        dest=a.x
        attack=False
        if command and w.stage=='trial':
            remaining=[obj for obj in w.targets.values() if obj.charges>0]
            if remaining:
                x=remaining[0].x
                dest=x-37
                attack=abs(a.x-dest)<40
            elif fired is None:
                C.action(s,'encounter_interact'); C.action(s,'encounter_confirm')
                assert w.aim and w.aim.confirmed
                fired=w.stageTick
        step(s,left=a.x>dest+2,right=a.x<dest-2,attack=attack)
        for e in list(s.events.values()):
            if e.kind=='shouki:WN15:destroyed' and e.value not in [d[1] for d in destroyed]:
                destroyed.append([elapsed+1,e.value])
        if w.stage=='collapse' or a.hp<hp:break
    return dict(idle=idle,reaction=reaction,delay=delay,first_target=ready,
                destroyed=destroyed,terminal_confirmed=fired,stage=w.stage,hp_before=hp,hp_after=a.hp)

if __name__=='__main__':
    rows=[run(0,0,True),*(run(r,d,False) for r in (15,24) for d in (0,15,30))]
    print([(r['stage'],r['hp_after'],r['terminal_confirmed'],r['destroyed']) for r in rows])
    assert rows[0]['stage']=='failure' and rows[0]['hp_after']<rows[0]['hp_before']
    assert all(r['stage']=='collapse' and r['hp_after']==r['hp_before'] and len(r['destroyed'])==4 for r in rows[1:])
    (ROOT/'evidence/boss-geometry/shouki-terminal-inputs.json').write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
