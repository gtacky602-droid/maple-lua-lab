"""Try safe guard withdrawal and ordinary dodge routes where the first policy failed."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step
from audit_ronova_shock_latency import run as shock
from audit_stygian_lane_routes import run as landing

def withdraw(mode,offset,reaction,latency,idle=False):
    s=C.new(12)
    C.action(s,'story_start')
    level=165 if mode=='extreme' else 30
    C.grantExp(s,LEVELS[level-1]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor')
    C.action(s,'story_accept:stygian-beidou-commission')
    C.enterStoryNode(s,'liyue-stygian-deck')
    C.action(s,'stygian_start:beidou:'+mode+':troupe')
    w=s.endgameRun
    b=w.boss
    a=s.actors[1]
    s.actors[2].hp=0
    for _ in range(900):
        if b.phase=='guard':break
        step(s)
    assert b.phase=='guard'
    a.x,a.dir,a.y,a.ground=b.x-offset,1,480,True
    hp=a.hp
    hint=C.frame(s,'rect','standard').endgameRun.hint
    arena=json.loads((ROOT/'content/stygian-matches.json').read_bytes())['matches']['beidou']['arena']
    guard=b.span
    reply=None
    hits=[]
    for t in range(guard+w.rules.tell+22):
        before=a.hp
        step(s,left=not idle and t>=reaction+latency and a.x>arena['left']+8)
        if not reply and b.move:
            assert b.move.key=='quiet'
            reply=dict(tick=t+1,left=b.move.lo,right=b.move.hi,x=a.x)
        if a.hp<before:hits.append(dict(tick=t+1,damage=before-a.hp))
    return dict(move='beidou_guard',mode=mode,offset=offset,reaction=reaction,latency=latency,idle=idle,
                hint=hint,reply=reply,hits=hits,hp_before=hp,hp_after=a.hp)

if __name__=='__main__':
    pairs=[(r,d) for r in (15,24) for d in (0,15,30)]
    guards=[withdraw(m,x,r,d,i) for m in ('normal','extreme') for x in (62,150)
            for r,d,i in [(0,0,True),*((r,d,False) for r,d in pairs)]]
    assert all(row['reply'] for row in guards)
    rns=[shock(x,b,r,d,route=route) for x in (80,176) for b in ('first','lock')
         for route in ('retreat','dodge') for r,d in pairs]
    xbs=[landing('XB05',x,b,r,d,route='dodge') for x in (80,176) for b in ('first','lock') for r,d in pairs]
    print('guard',[(m,sum(not v['hits'] for v in guards if v['mode']==m and not v['idle'])) for m in ('normal','extreme')])
    print('RN04 dodge',[(x,b,sum(not v['hits'] for v in rns if v['offset']==x and v['basis']==b and v['route']=='dodge')) for x in (80,176) for b in ('first','lock')])
    print('XB05 dodge',[(x,b,sum(not v['hits'] for v in xbs if v['offset']==x and v['basis']==b)) for x in (80,176) for b in ('first','lock')])
    (ROOT/'evidence/boss-geometry/alternative-routes.json').write_text(json.dumps(guards+rns+xbs,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
