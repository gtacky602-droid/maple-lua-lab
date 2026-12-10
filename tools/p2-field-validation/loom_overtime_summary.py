"""Reconcile 600-second receipts separately from observed extended outcomes."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
from loom_overtime import ORIGINAL, OUT, ROOT, REV, equivalent
import subprocess

def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))

def main():
    originals=sorted(ORIGINAL.glob('*.json.gz'))
    assert len(originals)==18
    selected=[p for p in originals if read(p)['result']['outcome']=='timeout']
    assert len(selected)==5
    rows=[]
    for p in selected:
        a=read(p);r=a['result']
        ext=OUT/'extended'/p.name
        b=read(ext);t=b['result'];checkpoint=t['checkpoint']
        assert not equivalent(r,checkpoint) and a['setup']==b['setup'] and a['proposal']==b['proposal']
        assert a['driverSha256']==b['originalDriver'] and a['sourceSha256']==b['sourceSha256']
        assert t['elapsedTicks']>r['elapsedTicks']
        assert t['damageEvents'][:len(r['damageEvents'])]==r['damageEvents']
        assert t['hurtEvents'][:len(r['hurtEvents'])]==r['hurtEvents']
        for hp,n in [(r['actorHp'],2),(t['actorHp'],2)]:
            assert len(hp)==n
        if t['outcome']=='win':assert t['bossHp']==0 and t['terminalState']['phase']=='respawn'
        if t['outcome']=='loss':assert bool(t['deathCause'])
        tail=t['damageEvents'][len(r['damageEvents']):]
        dealt=Counter();dealt_actor=Counter()
        for e in tail:
            dealt[str(e['target'])]+=e['amount']
            if e['target']==99000002:dealt_actor[str(e['actor'])]+=e['amount']
        final={'outcome':t['outcome'],'tick':t['elapsedTicks'],'seconds':t['simulatedSeconds'],'remainingBossHP':t['bossHp'],'actorHP':t['actorHp'],'terminal':t['terminalState'],'deathCause':t['deathCause'],'after600OutgoingEvents':len(tail),'after600HurtEvents':len(t['hurtEvents'])-len(r['hurtEvents']),'after600DamageByTarget':dict(dealt),'after600CoreDamageByActor':dict(dealt_actor),'finalOutgoingEvents':len(t['damageEvents']),'finalHurtEvents':len(t['hurtEvents'])}
        rows.append(dict(skill=r['skill'],gear=r['gear'],party=r['party'],seed=r['seed'],capSeconds=b['capSeconds'],
            originalFile=p.relative_to(ROOT).as_posix(),originalSha256=sha256(p.read_bytes()).hexdigest(),extendedFile=ext.relative_to(OUT).as_posix(),extendedSha256=sha256(ext.read_bytes()).hexdigest(),
            checkpoint=dict(ticks=r['elapsedTicks'],hp=r['actorHp'],remainingBossHP=r['bossHp'],frameHash=r['hpMoveTraceSha256'],frames=r['comparedFrames'],hurtEvents=len(r['hurtEvents']),outgoingEvents=len(r['damageEvents']),equalResultIncludingAllAttackAndHurtEvents=True,openingKeySetsSorted=True),final=final,observationIntervals=t['progression']))
    baseline=Counter(read(p)['result']['outcome'] for p in originals)
    resolved=baseline.copy();resolved.subtract({'timeout':5});resolved.update(r['final']['outcome'] for r in rows)
    result=dict(frozenCommit=subprocess.check_output(['git','rev-parse',REV],cwd=ROOT,text=True).strip(),
                original18=dict(baseline),extended18=dict(resolved),rows=rows)
    (OUT/'summary.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print([(r['gear'],r['party'],r['final']['outcome'],round(r['final']['seconds'],2)) for r in rows])
if __name__=='__main__':main()
