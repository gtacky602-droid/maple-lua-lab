"""Respond to active tell boxes and the visible approach of projectiles, using normal inputs."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

def run(key,reaction,delay,policy):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[143]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'sumeru-hub');C.enterStoryNode(s,'sumeru-heretic-lattice')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1]
    s.actors[2].hp=0
    w.cast,w.rest,w.form,w.firstTrial=None,0,2,False
    w.index=list(spec.p2Order.values()).index(key)+1
    a.x,a.y,a.ground,a.inv=(480 if key=='WH15' else w.primary.x-80),480,True,0
    step(s)
    c=w.cast
    assert c.key==key
    melee={'WH15':{},'WH16':{35:1,167:2},'WH17':{95:1}}[key]
    shots={'WH15':(108,252),'WH16':(330,),'WH17':()}[key]
    damage=[]
    decisions=[]
    target=a.x
    pending=[]
    jumps=[]
    ledge=None
    for t in range(c.move.total-1):
        earliest={'WH15':60,'WH16':35,'WH17':95}[key]
        if t==earliest and policy=='upper_ledge':
            v=C.frame(s,'rect','standard').weeklyBoss.heretic
            assert len(v.warnings)>0
            choices=[p for p in s.platforms.values() if p.y<480]
            p=min(choices,key=lambda p:abs(a.x-(p.x+p.w/2)))
            ledge=p.x+p.w/2
            pending.append((t+reaction+delay,ledge))
            decisions.append(dict(cue=t,kind='first_band_to_upper_ledge',dest=ledge))
        if t in melee and policy!='upper_ledge':
            view=C.frame(s,'rect','standard').weeklyBoss.heretic
            boxes=[z for z in view.warnings.values() if z.y-z.h<=a.y<=z.y+4]
            near=next((z for z in boxes if z.lo-8<=a.x<=z.hi+8),None)
            if near:
                lo,hi=near.lo-20,near.hi+20
                dest=lo if abs(a.x-lo)<abs(a.x-hi) else hi
                pending.append((t+reaction+delay,dest))
            decisions.append(dict(cue=t,kind='visible_floor_band',dest=pending[-1][1] if near else None))
        if key=='WH15' and policy=='forecast_jump' and t in (60,204):
            view=C.frame(s,'rect','standard').weeklyBoss.heretic
            assert len(view.warnings)>0
            # Calibrated at this fixed center start from the two idle hits at 143/287.
            due=max(t+reaction+delay,t+83-23)
            jumps.append(due)
            decisions.append(dict(cue=t,kind='fixed_lane_practiced_jump',command=due))
        # At spawn+1 the projectile crossed two observed positions. A practiced
        # player can estimate arrival, but can only act after reaction and delivery.
        if t-1 in shots and len(c.shots):
            p=min(c.shots.values(),key=lambda p:abs(p.y-(a.y-36)))
            travel=(a.x-p.x)/p.vx if p.vx else -1
            if travel>=0:
                due=max(t+reaction+delay,round(t+travel)-24)
                jumps.append(due)
                decisions.append(dict(cue=t,kind='two_visible_projectile_positions',command=due))
        for due,dest in pending:
            if t==due and policy!='idle':target=dest
        jump=policy in ('walk_jump','forecast_jump') and any(due<=t<due+36 for due in jumps)
        if policy=='upper_ledge' and ledge and target==ledge:
            jump=abs(a.x-ledge)<140 and a.y>340
        if jump and a.ground:C.action(s,'jump')
        prev=a.hp
        step(s,left=a.x>target+2,right=a.x<target-2,jump=jump)
        if a.hp<prev:damage.append(dict(tick=t+1,before=prev,after=a.hp))
    return dict(card=key,reaction=reaction,delay=delay,policy=policy,decisions=decisions,damage=damage,hp=a.hp)

if __name__=='__main__':
    rows=[run(key,r,d,p) for key in ('WH15','WH16','WH17') for r,d,p in
          [(0,0,'idle'),*((r,d,p) for p in ('walk','walk_jump','upper_ledge') for r in (15,24) for d in (0,15,30))]]
    rows.extend(run('WH15',r,d,'forecast_jump') for r in (15,24) for d in (0,15,30))
    print([(k,p,sum(not v['damage'] for v in rows if v['card']==k and v['policy']==p))
           for k in ('WH15','WH16','WH17') for p in ('idle','walk','walk_jump','upper_ledge')])
    assert all(v['damage'] for v in rows if v['policy']=='idle'),[v for v in rows if v['policy']=='idle']
    (ROOT/'evidence/boss-geometry/heretic-mimic-inputs.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
