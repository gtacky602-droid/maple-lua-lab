"""Cross the ice-wave lane by walking, jumping or using the standard dash."""
import argparse,gzip,json
from pathlib import Path
from audit_wolf_charge_geometry import runtime
from audit_wolf_spin_inputs import setup
from check_andrius_wave_geometry import OUT

def test(gil,version,geom):
    vm,C,_=runtime(gil)
    route=vm.execute((Path(__file__).parent/'probe_andrius_wave_inputs.lua').read_text('utf8'))
    trials=[];edges=[]
    for origin,side in ((210,1),(750,-1),(480,-1),(480,1)):
        laneStart=origin+side*70
        key='WA07-'+('L' if side<0 else 'R')+'-'+str(origin)
        first=geom[key]['oldFirstCue' if version=='old' else 'firstCue']
        states=[('ground',laneStart+side*dx,480,0) for dx in (-29,-15,0,25,55,110,220,370,530,649)]
        states+=[('air',laneStart+side*80,385,-170),('descent',laneStart+side*80,405,150)]
        s,w,a=setup(C,vm,origin,side,origin,'WA07');_,spec=C.currentWeeklyBoss(s)
        states += [('platform',p.x+p.w/2,p.y,0) for p in spec.platforms.values() if p.y<480]
        for place,x,y,vy in states:
            if x<20 or x>940:continue
            for reaction in (15,24):
                for lag in (0,15,30):
                    for policy in ('idle','walk','jump','cross'):
                        s,w,a=setup(C,vm,origin,side,x,'WA07')
                        a.y,a.vy,a.ground=y,vy,place in ('ground','platform')
                        hits=route(C,s,a,side,first,laneStart,origin,reaction,lag,policy)
                        trials.append([key,place,x,y,reaction,lag,policy,first,[list(h.values()) for h in hits.values()]])
        # Use the same callback as the moving cast. Offsets include exact tangencies.
        end=laneStart+side*650/78;lo,hi=sorted((laneStart,end))
        center=(lo+hi)/2
        offsets=(-.01,0,.01)
        positions=[(x+eps,480) for x in (lo-28,hi+28) for eps in offsets]
        positions += [(center,y+eps) for y in (448,534) for eps in offsets]
        positions += [(hi+10+10.8,466-14.4+eps) for eps in offsets]
        for x,y in positions:
            s,w,a=setup(C,vm,origin,side,x,'WA07');a.y=y
            old=a.hp
            C.hitFieldCapsule(s,vm.table(id=w.primary.id,owner=w.primary,y=466,damageSkill='WA07'),vm.table(),lo,hi,466,18,w.cast.move.damage)
            predicted=max(0,lo-x-10,x-10-hi)**2+max(0,y-50-466,466-y)**2<18**2
            assert (a.hp<old)==predicted,(key,x,y,predicted,a.hp,old)
            edges.append([key,x,y,old,a.hp])
    return dict(trials=trials,edges=edges)

def summary(rows):
    conditions={}
    for key,place,x,y,r,d,policy,first,hits in rows:conditions.setdefault((key,place,x,y,r,d),{})[policy]=not hits
    return dict(conditions=len(conditions),safeAny=sum(any(v.values()) for v in conditions.values()),
                safeByPolicy={p:sum(v[p] for v in conditions.values()) for p in ('idle','walk','jump','cross')},
                unresolved=[list(k) for k,v in conditions.items() if not any(v.values())])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('before','after'):p.add_argument(k,type=Path)
    a=p.parse_args()
    geom=json.loads((OUT/'results.json').read_bytes())['cases']
    data={mode:test(gil,mode,geom) for mode,gil in [('old',a.before),('web',None),('packed',a.after)]}
    assert data['web']==data['packed'] and data['old']['edges']==data['packed']['edges']
    result={k:summary(v['trials']) for k,v in data.items()}
    (OUT/'inputs.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
    (OUT/'input-traces.json.gz').write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
