"""Compare stationary, ordinary retreat and deliberately entering the locked tail lane."""
import json
from audit_boss_reaction_routes import C,LEVELS,ROOT,step

MOVES=('WZ02','WZ04','WZ04.infused','WZ05','WZ05.electro','WZ05.cryo','WZ09')

def replay(key,basis,reaction,latency,route):
    s=C.new(12)
    C.action(s,'story_start')
    C.grantExp(s,LEVELS[31]['maple_reference_total_exp_to_reach'],'quest')
    C.enterStoryNode(s,'liyue-harbor');C.enterStoryNode(s,'azhdaha-dragon-seal-arena')
    w,spec=C.currentWeeklyBoss(s)
    a=s.actors[1];s.actors[2].hp=0
    id=key[:4]
    w.form=3 if '.' in key else 1
    second='cryo' if key.endswith('cryo') else 'electro'
    w.pair[1],w.pair[2]='pyro',second
    w.rest=0
    if id=='WZ09':w.primary.hp=w.primary.maxhp*.65
    else:w.index=list(spec.orders[w.form].values()).index(id)+1
    start=w.primary.x-(10 if id in ('WZ04','WZ05') else 82 if id=='WZ02' else 0)
    a.x,a.y,a.vy,a.ground,a.inv=start,480,0,True,0
    step(s)
    c=w.cast
    assert c and c.variant==key,(key,w.phase)
    lock=c.move.locks[1]
    cue=0 if basis=='first' else lock
    hp=a.hp
    hits=[]
    obj=[]
    for t in range(c.move.recovery):
        if t==cue:
            f=C.frame(s,'rect','standard')
            colors=('#ffebad',) if id=='WZ02' else ('#fff0b6',)
            assert any(d.color in colors for d in f.draws.values())
        # Moving behind a tail-aimed boss after final facing lock provokes the hit.
        # All other runs can act only after the selected cue and reaction.
        goal=None
        if route=='cross' and t>=lock:goal=c.zone
        elif route in ('walk','dodge') and t>=cue+reaction+latency:
            goal=48 if a.x<=c.origin else spec.width-48
        if route=='dodge' and t>=cue+reaction+latency:
            if id=='WZ09':
                upcoming=any(t<=v[1]<=t+6 and abs(a.x-c.origin)<=(281 if i==6 else 211)+10 for i,v in c.move.windows.items())
            else:
                # Use the approaching floor wave and known pulse interval; only dodge near contact.
                origin=c.origin+c.dir*82
                upcoming=any(0<=t+6-v[1]<36 and abs(abs(a.x-origin)-211*(t+6-v[1])/36)<35 for v in c.move.windows.values())
            if upcoming and (a.cd.dodge or 0)<=0:C.action(s,'dodge')
        before=a.hp
        step(s,left=goal is not None and a.x>goal+2,right=goal is not None and a.x<goal-2)
        if a.hp<before:hits.append(dict(tick=t+1,loss=before-a.hp,x=round(a.x,1),age=t+1-lock))
        if t==lock:obj.append(dict(tick=t,locked_zone=c.zone,hero=round(a.x,1),origin=c.origin))
    return dict(move=key,basis=basis,route=route,reaction=reaction,latency=latency,start=start,
                marks=obj,hp_before=hp,hp_after=a.hp,cue=cue,lock=lock,hits=hits)
if __name__=='__main__':
    rows=[replay(m,b,r,d,p) for m in MOVES for b,r,d,p in
        [('first',0,0,'idle'),*([('lock',0,0,'cross')] if m[:4] in ('WZ04','WZ05') else []),
         *((b,r,d,'walk') for b in ('first','lock') for r in (15,24) for d in (0,15,30))]]
    for m in MOVES:
        print(m,[(b,sum(not v['hits'] for v in rows if v['move']==m and v['basis']==b and v['route']=='walk')) for b in ('first','lock')],
              [(v['route'],len(v['hits'])) for v in rows if v['move']==m and v['route']!='walk'])
    from argparse import ArgumentParser
    parser=ArgumentParser()
    parser.add_argument('--out',required=True)
    from pathlib import Path
    parser.add_argument('--dodge-only',action='store_true')
    args=parser.parse_args()
    if args.dodge_only:
        rows=[replay(m,b,r,d,'dodge') for m in ('WZ02','WZ09') for b in ('first','lock') for r in (15,24) for d in (0,15,30)]
    Path(args.out).write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
