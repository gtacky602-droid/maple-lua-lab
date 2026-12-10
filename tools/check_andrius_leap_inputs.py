"""Check delayed walking, jump, dodge and upper-platform routes against the real WA03 landing callback."""
import argparse,gzip,json
from pathlib import Path
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_leap_geometry import OUT,TOP

DELAYS=[(15,0),(15,15),(15,30),(24,0),(24,15),(24,30)]
POLICIES=('idle','walk','jump','dodge','platform')
# Reported only: a jump pressed the moment the input arrives may land before tick 108.
EXTRA=('jumpNow',)
ORIGIN=480


def rows(v):
    return [list(r.values()) for r in v.values()]


def run(gil,version,cues):
    vm,C,_=runtime(gil)
    route=vm.execute((Path(__file__).parent/'probe_andrius_leap_routes.lua').read_text('utf8'))
    out=[];edges=[]
    for side in (-1,1):
        key='WA03-'+('R' if side>0 else 'L')
        obs=cues[key]['firstOldCue' if version=='old' else 'firstNewCue']
        s,w,a=setup(C,vm,ORIGIN,side,ORIGIN,'WA03')
        _,spec=C.currentWeeklyBoss(s)
        # near / mid / far on the floor, the wall-side edge of a clamped landing, and airborne starts.
        setups=[(name,ORIGIN+side*x,480,0) for name,x in (('near',60),('mid',180),('far',330),('wall',356))]
        setups += [('air',ORIGIN+side*180,382,-130),('falling',ORIGIN+side*180,404,135)]
        # Every 20 px of the floor on this side of the wolf, including spots beyond the clamped landing.
        setups += [('floor',x,480,0) for x in range(20,941,20) if (x-ORIGIN)*side>0 or x==ORIGIN and side<0]
        for p in spec.platforms.values():
            if p.y<480 and (p.x+p.w/2-ORIGIN)*side>0:
                setups.append(('platform',p.x+p.w/2,p.y,0))
        for place,x,y,vy in setups:
            for reaction,lag in DELAYS:
                for policy in (*POLICIES,*EXTRA):
                    st,_,hero=setup(C,vm,ORIGIN,side,x,'WA03')
                    hero.y,hero.vy,hero.ground=y,vy,place not in ('air','falling')
                    hits,keys=route(C,st,hero,obs,reaction,lag,policy)
                    out.append([side,place,x,y,reaction,lag,policy,obs,rows(hits),rows(keys)])
        # The gameplay callback sees the actor's ten-pixel half width and fifty-pixel height.
        lo,hi=ORIGIN+side*180-88,ORIGIN+side*180+88
        samples=[(edge+offset,480) for edge in (lo-10,hi+10) for offset in (-.01,0,.01)]
        samples += [((lo+hi)/2,y+offset) for y in (TOP,530) for offset in (-.01,0,.01)]
        for x,y in samples:
            state,wolf,hero=setup(C,vm,ORIGIN,side,x,'WA03');hero.y=y
            src=vm.table(owner=wolf.primary,id=wolf.primary.id,y=480,damageSkill='WA03',damageElement='cryo')
            before=hero.hp
            C.hitFieldArea(state,src,vm.table(),lo,hi,TOP,wolf.cast.move.damage,480)
            hit=hero.hp<before
            assert hit==(x+10>lo and x-10<hi and y>TOP and y-50<480)
            edges.append([side,x,y,hit,before,hero.hp])
    return dict(routes=out,edges=edges)


def stats(routes):
    groups={}
    for side,place,x,y,reaction,lag,policy,cue,hits,keys in routes:
        groups.setdefault((side,place,x,y,reaction,lag),{})[policy]=not hits
    extra={k:sum(g[k] for g in groups.values()) for k in EXTRA}
    table={}
    for (side,place,x,y,reaction,lag),g in groups.items():
        cell=table.setdefault(f'{reaction}+{lag}',{k:[0,0] for k in (*POLICIES,'any')})
        for k in POLICIES:
            cell[k][0]+=g[k];cell[k][1]+=1
        cell['any'][0]+=any(g[k] for k in POLICIES);cell['any'][1]+=1
    return dict(conditions=len(groups),safeAny=sum(any(g[k] for k in POLICIES) for g in groups.values()),reportedOnly=extra,
        safeByPolicy={k:sum(g[k] for g in groups.values()) for k in POLICIES},
        byDelay=table,
        byStart={f'{"R" if k[0]>0 else "L"}/{k[1]}/{k[4]}+{k[5]}':{p:bool(ok) for p,ok in g.items()} for k,g in groups.items()},
        unresolved=[list(k) for k,v in groups.items() if not any(v[p] for p in POLICIES)],
        walkFails=[list(k) for k,v in groups.items() if not v['walk']])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('before',type=Path)
    p.add_argument('after',type=Path,nargs='?')
    a=p.parse_args();cues=json.loads((OUT/'results.json').read_bytes())['cases']
    versions=[('old',a.before),('web',None)]+([('packed',a.after)] if a.after else [])
    results={k:run(gil,k,cues) for k,gil in versions}
    new=results['packed' if a.after else 'web']
    if a.after:assert results['web']==results['packed']
    assert results['old']['edges']==new['edges']
    summary={k:stats(v['routes']) for k,v in results.items()}
    for version,result in results.items():
        for side,place,x,y,reaction,lag,policy,cue,hits,keys in result['routes']:
            # Standing inside the shown box is always hit; only the upper platform is a no-input refuge.
            centre=min(750,max(210,x))
            inside=place!='platform' and x+10>centre-88 and x-10<centre+88
            if policy=='idle':assert bool(hits)==inside,(version,side,place,x,reaction,lag)
            if not inside:assert not hits,(version,side,place,x,policy)
            assert all(108<=h[0]<120 for h in hits)
    final=summary['packed' if a.after else 'web']
    assert not final['unresolved'],final['unresolved']
    assert not final['walkFails'],final['walkFails']
    (OUT/'inputs.json').write_text(json.dumps(summary,indent=2)+'\n','utf8')
    (OUT/'input-traces.json.gz').write_bytes(gzip.compress(json.dumps(results,separators=(',',':')).encode(),mtime=0))
    for k,v in summary.items():
        print(k,v['conditions'],v['safeByPolicy'],'any',v['safeAny'])
        for d,cell in v['byDelay'].items():print(' ',d,cell)
