"""Apply normal play inputs through the true pillar/expiry branches on the named packed stage."""
import argparse,json
from pathlib import Path
from audit_primal_trials import prepare
import audit_primal_catastrophe_inputs as existing

def sample(vm,C,init,precursor,cuts,r,lag,policy):
    s,w,spec,a=init(cuts,precursor,-1)
    a.x=w.left+90;h0=a.hp;hits=[];wave=[];at=None
    for t in range(1500):
        c=w.cast
        if not c:break
        if c.key=='WG15' and at is None:at=t
        elapsed=c.t
        jump=policy=='jump' and c.key=='WG15' and elapsed>=max(r+lag,160)
        dodge=policy=='dodge' and c.key=='WG15' and elapsed==max(r+lag,174)
        if jump and a.ground:C.action(s,'jump')
        if dodge:C.action(s,'dodge')
        old=a.hp
        C.step(s,1/60,vm.table(jump=jump,right=policy=='walk' and c.key=='WG15' and elapsed>=r+lag))
        if a.hp<old:
            (hits if c.key=='WG15' else wave).append([c.key,elapsed+1,old,a.hp])
        if a.hp<=0 or (c.key=='WG15' and elapsed>=192):break
    assert at is not None,(precursor,policy)
    return {'precursor':precursor,'cuts':cuts,'reaction':r,'lag':lag,'policy':policy,'firstDarkStarAt':at,'hpBeforeTrial':h0,'hpAfter':a.hp,'waveDamage':wave,'catastropheDamage':hits}

def pillars(vm,C,init,cuts,reaction,delay,jump_waves,turn_and_drop=False):
    s,w,spec,a=init(cuts,'WG14',-1);a.x=w.left+90
    hp=a.hp;damage=[];pillar_close=[];jumps=[];positions=[];last=None
    for _ in range(1400):
        c=w.cast
        if c.key!='WG14':break
        t=c.t;go=t>=spec.gate.opens+reaction+delay
        next_object=next((o for o in w.objects.values() if o.hp>0),None)
        dest=next_object.x-40 if go and next_object else a.x
        jumping=jump_waves and any(max(at-26,at-76+reaction+delay)<=t<at+6 for at in (300,660,960))
        if jumping and a.ground:
            C.action(s,'jump');jumps.append(t)
        old=a.hp
        left,right=a.x>dest+2,a.x<dest-2
        if turn_and_drop and go and next_object:
            left,right=a.x>dest+14,a.x<dest-14
            if not left and not right and a.dir<0:right=True
            if a.ground and a.y<spec.floorY-20 and not jumping:C.action(s,'drop')
        C.step(s,1/60,vm.table(left=left,right=right,jump=jumping,attack=go and abs(a.x-dest)<38))
        if t%48==0:positions.append([t,round(a.x,2),round(a.y,2),a.dir,round(dest,2)])
        if a.hp<old:damage.append([t+1,old,a.hp])
        remaining=sum(o.hp for o in w.objects.values())
        if remaining!=last:pillar_close.append([t+1,remaining]);last=remaining
        if a.hp<=0:break
    return {'cuts':cuts,'reaction':reaction,'lag':delay,'turnAndDrop':turn_and_drop,'jumpWaves':jump_waves,'result':w.cast.key,'hpBefore':hp,'hpAfter':a.hp,'hit':damage,'jumpAt':jumps,'positions':positions,'pillarHp':pillar_close}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('readback',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    vm,core,init,_=prepare(a.readback,None)
    existing.C=core;existing.step=lambda s,**inputs:core.step(s,1/60,vm.table_from(inputs))
    trials=[existing.run(0,0,True)]
    failures=[];wave_reactions=[]
    for reaction in [15,24]:
        for lag in [0,15,30]:
            trials.extend(existing.run(reaction,lag,False,jump) for jump in (False,True))
            for cuts in [0,3]:
                for jump in [False,True]:
                    for turn in [False,True]:wave_reactions.append(pillars(vm,core,init,cuts,reaction,lag,jump,turn))
            for prior in ['WG14','WG16']:
                for cuts in [0,3]:
                    for policy in ['walk','jump','dodge']:
                        failures.append(sample(vm,core,init,prior,cuts,reaction,lag,policy))
    failures.extend(sample(vm,core,init,prior,cuts,0,0,'idle') for prior in ['WG14','WG16'] for cuts in [0,3])
    assert trials[0]['result']=='downed' and all(row['result']=='seals_broken' for row in trials[1:])
    a.output.write_text(json.dumps({'pillars':trials,'expiredTrial':failures,'perWaveReaction':wave_reactions},indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
