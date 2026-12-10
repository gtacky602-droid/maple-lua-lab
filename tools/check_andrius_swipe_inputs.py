"""Check delayed player inputs, terrain starts, and body edges against the real WA01 hit callback."""
import argparse,gzip,json
from pathlib import Path
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_swipe_geometry import OUT


def run(gil,version,cues):
    vm,C,_=runtime(gil)
    route=vm.execute((Path(__file__).parent/'probe_wolf_swipe_routes.lua').read_text('utf8'))
    rows=[];edges=[]
    for side in (-1,1):
        origin=480;lo,hi=sorted((origin+side*20,origin+side*176))
        s,w,a=setup(C,vm,origin,side,origin,'WA01')
        _,spec=C.currentWeeklyBoss(s)
        setups=[('ground',origin+side*x,480,0) for x in (10,20,35,70,98,145,176,185,210)]
        setups += [('air',origin+side*98,382,-130),('falling',origin+side*98,404,135)]
        for p in spec.platforms.values():
            if p.y<480:
                setups.append(('platform',p.x+p.w/2,p.y,0))
        for place,x,y,vy in setups:
            for reaction,lag in [(15,0),(15,15),(15,30),(24,0),(24,15),(24,30)]:
                for policy in ('idle','walk','jump','dodge'):
                    st,_,hero=setup(C,vm,origin,side,x,'WA01')
                    hero.y,hero.vy,hero.ground=y,vy,place not in ('air','falling')
                    obs=cues['WA01-'+('R' if side>0 else 'L')]['firstOldCue' if version=='old' else 'firstNewCue']
                    result=route(C,st,hero,lo,hi,obs,reaction,lag,policy)
                    hits=[list(r.values()) for r in result.values()]
                    rows.append([side,place,x,y,reaction,lag,policy,obs,hits])
        # The gameplay callback sees the actor's ten-pixel half width and fifty-pixel height.
        samples=[(edge+offset,480) for edge in (lo-10,hi+10) for offset in (-.01,0,.01)]
        samples += [((lo+hi)/2,y+offset) for y in (410,530) for offset in (-.01,0,.01)]
        for x,y in samples:
            state,wolf,hero=setup(C,vm,origin,side,x,'WA01');hero.y=y
            src=vm.table(owner=wolf.primary,id=wolf.primary.id,y=480,damageSkill='WA01',damageElement='cryo')
            before=hero.hp
            C.hitFieldArea(state,src,vm.table(),lo,hi,410,wolf.cast.move.damage,480)
            hit=hero.hp<before
            assert hit==(x+10>lo and x-10<hi and y>410 and y-50<480)
            edges.append([side,x,y,hit,before,hero.hp])
    return dict(routes=rows,edges=edges)


def stats(rows):
    groups={}
    for side,place,x,y,reaction,lag,policy,cue,hits in rows:
        groups.setdefault((side,place,x,y,reaction,lag),{})[policy]=not hits
    return dict(conditions=len(groups),safeAny=sum(any(g.values()) for g in groups.values()),
        safeByPolicy={k:sum(g[k] for g in groups.values()) for k in ('idle','walk','jump','dodge')},
        unresolved=[list(k) for k,v in groups.items() if not any(v.values())])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):p.add_argument(k,type=Path)
    a=p.parse_args();cues=json.loads((OUT/'results.json').read_bytes())['cases']
    results={k:run(gil,k,cues) for k,gil in [('old',a.before),('packed',a.after),('web',None)]}
    assert results['web']==results['packed']
    assert results['old']['edges']==results['packed']['edges']
    summary={k:stats(v['routes']) for k,v in results.items()}
    assert not summary['packed']['unresolved'],summary['packed']['unresolved']
    (OUT/'inputs.json').write_text(json.dumps(summary,indent=2)+'\n','utf8')
    (OUT/'input-traces.json.gz').write_bytes(gzip.compress(json.dumps(results,separators=(',',':')).encode(),mtime=0))
