"""Test both forced-down objectives at each normal movement and input delay from seven starts."""
import json
from audit_ronova_verdicts import ROOT,starts,lane,advance,view,authority_hits,check_miss,fixed_card

def run(key,start,side,reaction,delay):
    s,c,a=fixed_card(key,start,side)
    spawn,close,verdict=(60,660,708) if key=='RN06' else (252,612,840)
    advance(s,spawn)
    first=view(s)
    assert first.goal==2
    points=sorted([p.x for p in first.shadows.values() if p.y==lane['floor']-24],key=lambda x:abs(a.x-x))
    targets=points[:2-first.found]
    decisions=[]
    for target in targets:
        seen=c.t
        advance(s,reaction+delay)
        while c.t<close and abs(a.x-target)>13:
            advance(s,left=a.x>target,right=a.x<target)
        decisions.append(dict(seen=seen,ready=seen+reaction+delay,arrived=c.t,x=round(a.x,2)))
    found=view(s).found
    gate_at=None
    if key=='RN08':
        advance(s,max(0,612-c.t))
        opened=view(s)
        if opened.gate:
            target=opened.gate.x
            advance(s,reaction+delay)
            while c.t<verdict and abs(a.x-target)>13:
                advance(s,left=a.x>target,right=a.x<target)
            gate_at=c.t
    advance(s,max(0,verdict+1-c.t))
    return dict(card=key,start=start,actor=side,reaction=reaction,delay=delay,
                first_shadow=spawn,collected=found,decisions=decisions,gate_arrival=gate_at,judgment=verdict,
                down_ticks=authority_hits(s,c),hp_after=a.hp)

if __name__=='__main__':
    rows=[run(key,x,side,r,d) for key in ('RN06','RN08') for x in starts
          for side in ('player','companion') for r in (15,24) for d in (0,15,30)]
    controls={k:check_miss(k,t) for k,t in [('RN06',708),('RN08',840)]}
    for k in controls:
        subset=[r for r in rows if r['card']==k]
        print(k,len(subset),sum(not r['down_ticks'] and r['hp_after']>0 for r in subset),flush=True)
    (ROOT/'evidence/boss-geometry/ronova-objective-latency.json').write_text(
        json.dumps(dict(mode='extreme',stationary=controls,routes=rows),indent=2)+'\n',encoding='utf8')
