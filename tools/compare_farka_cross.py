"""Audit the complete input clock and compare the locked cross-slash with its previous warning."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from collect_farka_r510 import seed_for
from compare_p2_farka_display import outcome


def trace(record, version, kin, reaction, lag):
    r=record['result']
    assert record['farkaDisplay']['version']==version and r['seed']==seed_for(kin)
    assert r['allKeysDelayed'] and r['interval']==12 and r['party']=='ayaka'
    assert r['timingProfile']=={'reaction':reaction,'delay':lag,'policy':'near-edge'}
    assert r['opening']['heroHp']==677 and r['opening']['allyHp']==548
    assert r['opening']['bossHp']==259700 and record['setup']['limit']==240
    assert r['responseLog'][0]['move']=='FK01' and r['responseLog'][0]['cue']==33
    assert r['responseLog'][0]['firstActive']==147
    for row in r['plans']+r['releases']:
        assert row['decision']-row['seen']==reaction and row['arrives']-row['decision']==lag
    for row in r['responseLog']:
        assert row['decision']-row['cue']==reaction and row['due']-row['decision']==lag
        assert row['delivered']==(row['due'] if row['due']<r['elapsedTicks'] else None)
    crosses=[row for row in r['responseLog'] if row['move']=='FK04']
    ticks=sorted(round(e['t']*60) for e in r['hurtEvents'] if e['sourceSkill']=='FK04')
    hurts=Counter(e['sourceSkill'] for e in r['hurtEvents'])
    fatal=r['hurtEvents'][-1] if outcome(r)=='defeat' and r['hurtEvents'] else None
    return {'ending':outcome(r),'seconds':r['elapsedTicks']/60,'bossHp':r['bossHp'],'actorHp':r['actorHp'],
            'displayedFirstCue':r['responseLog'][0],'crossControls':crosses,'crossContacts':ticks,
            'receivedByMove':hurts,'fatalContact':fatal,'deliveredBatches':r['deliveries'],
            'deliveredActions':r['deliveredActions'],'normalPlans':len(r['plans']),
            'planByActor':dict(Counter(row['actor'] for row in r['plans'])),
            'releases':len(r['releases'])}


def report(root):
    result={}
    for reaction,lag in ((15,15),(24,30)):
        rows=[]
        for index in range(900,904):
            def get(version):
                path=root/version/f'r{reaction}-d{lag}'/str(index)/'expert-ahead-ayaka.json.gz'
                return json.loads(gzip.decompress(path.read_bytes()))
            old,new=get('r510'),get('r523')
            for key in ('driverSha256','sourceSha256','setup','proposal','capSeconds'):
                assert old[key]==new[key]
            pair=[trace(record,version,index,reaction,lag) for version,record in [('r510',old),('r523',new)]]
            common=min(row['seconds'] for row in pair)
            for row,record in zip(pair,(old,new)):
                events=record['result']['hurtEvents']
                row['commonHurtCounts']=Counter(e['sourceSkill'] for e in events if e['t']<=common)
                row['commonDamageBySkill']=Counter()
                for event in record['result']['damageEvents']:
                    if event['at']<=common and event['target']==record['setup']['entity']:
                        key=f"{event['actor']}/{event['skill']}"
                        row['commonDamageBySkill'][key]+=event['amount']
            rows.append({'index':index,'seed':seed_for(index),'matchedSeconds':common,'r510':pair[0],'r523':pair[1]})
        result[f'r{reaction}-d{lag}']=rows
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    cli.add_argument('out',type=Path)
    args=cli.parse_args()
    pairs=report(args.root)
    args.out.write_text(json.dumps(pairs,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for cell,rows in pairs.items():
        print(cell,[(k,dict(Counter(r[k]['ending'] for r in rows)),
                     sum(r[k]['commonHurtCounts'].get('FK04',0) for r in rows)) for k in ('r510','r523')])
