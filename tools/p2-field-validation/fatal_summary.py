"""Build an independently joined 415-attempt ledger from the new replay sidecars."""
import argparse,csv,gzip,hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
from fatal_catalog import HERE,STYG,trials

def packed(path,data):
    path.write_bytes(gzip.compress(('\n'.join(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False) for v in data)+'\n').encode(),mtime=0))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archived', action='store_true',help='Verify the committed replay proof without running Chrome again.')
    archived={row['key']:row for row in map(json.loads,gzip.open(HERE/'fatal-replays.jsonl.gz','rt',encoding='utf8'))} if parser.parse_args().archived else {}
    ledger=[];proofs=[]; groups=defaultdict(Counter)
    driver=(HERE.parents[1]/'tools/web_boss_driver.js').read_text(encoding='utf8')
    driver_hash=hashlib.sha256(driver.encode()).hexdigest()
    for row in trials():
        raw=row['raw']['result'];key=row['key']; outcome=raw['outcome']
        cell=(raw['bossId'],row['mode'],raw['skill'],raw['gear'],'solo' if raw['party']=='solo' else 'companion')
        proof=None;stage='historical' if row['prior'] else 'not-a-loss' if outcome!='loss' else 'unresolved'
        if stage=='unresolved':
            hits=list((HERE/'replays').glob('*/'+key+'.json'))
            if not archived and len(hits)!=1:raise ValueError((key,hits))
            assert (row['raw'].get('driverSha256') or row['raw']['sources']['policy/web_boss_driver.js'])==driver_hash
            if archived: proof=archived[key]
            else:
                proof=json.loads(hits[0].read_bytes())
                proof['gameRoot']='37dd35fd' if hits[0].parent.name=='frozen' else '8ce437b6'
            assert proof['key']==key and proof['sourceSha256']==row['sha'] and proof['seed']==raw['seed']
            if proof.get('fatal'):
                assert proof['mismatch']==[] and proof['traceExpected']==proof['traceObserved']==raw['hpMoveTraceSha256']
                fatal=proof['fatal']
                hits=[h for h in raw['hurtEvents'] if h.get('sourceSkill')==fatal['skill'] and h['actor']==fatal['actor'] and h['source']==fatal['source'] and h['amount']==fatal['damage'] and abs(h['t']*60-fatal['tick'])<1e-5]
                assert len(hits)==1 and fatal['hpAfter']==0<fatal['hpBefore']<=fatal['damage']
                assert any(d['hp']==[0,0] and d['actor']==fatal['actor'] and d['before']==fatal['hpBefore'] and d['after']==0 and abs(d['t']*60-fatal['tick'])<1e-5 for d in proof['drops'])
                stage='confirmed-replay'
            proofs.append(proof)
        groups[cell][stage]+=1
        ledger.append(dict(key=key,boss=raw['bossId'],controller=row['boss'],mode=row['mode'],skill=raw['skill'],gear=raw['gear'],party=raw['party'],seed=raw['seed'],status=stage,outcome=outcome,originalCause=row['prior'] or None,
                           recovered=(proof or {}).get('fatal'),originalSHA256=row['sha'],source=row['path'],policy=row['policy'],elapsedTicks=raw['elapsedTicks']))
    assert len(ledger)==415 and len(proofs)==124 and len(groups)==270
    with (STYG/'all-270-cells.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            c=groups[tuple(r[k] for k in ('boss','mode','skill','gear','party'))]
            assert sum(c.values())==int(r['attempts']) and c['confirmed-replay']+c['unresolved']==int(r['unknownDeaths'])
    packed(HERE/'original-415.jsonl.gz',ledger);packed(HERE/'fatal-replays.jsonl.gz',proofs)
    totals=Counter(row['status'] for row in ledger)
    result={'driverSha256':driver_hash,'attempts':len(ledger),'cells':len(groups),'byStatus':dict(totals),'bosses':{}}
    for boss in sorted({row['controller'] for row in ledger}):
        chosen=[r for r in ledger if r['controller']==boss]
        rec=[r for r in chosen if r['status']=='confirmed-replay']
        result['bosses'][boss]={'attempts':len(chosen),'losses':sum(r['outcome']=='loss' for r in chosen),'originalUnknown':sum(r['status'] in ('confirmed-replay','unresolved') for r in chosen),'recovered':len(rec),'remaining':sum(r['status']=='unresolved' for r in chosen),'moves':dict(Counter(r['recovered']['skill'] for r in rec))}
    (HERE/'summary.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(result)
if __name__=='__main__':main()

