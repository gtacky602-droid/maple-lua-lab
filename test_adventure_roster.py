"""Reconcile the reloaded story save with the complete playable encounter catalogs."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from runtime import ROOT
from savegame import validate_save
from story_scope import suspended_stage_returns

def read(path):
    return json.loads((ROOT/path).read_bytes())


def write(path,data):
    (ROOT/path).write_bytes((json.dumps(data,ensure_ascii=False,sort_keys=True)+'\n').encode())

save=validate_save(read('evidence/remaining-survey-save.json'))
end=save['endgame']
fields=read('content/field-boss-spawns.json')['fieldBosses']
weekly=read('content/weekly-boss-spawns.json')['weeklyBosses']
duels=read('content/stygian-matches.json')['matches']
groups={k:{} for k in ('field','legend','weekly','stygian')}
for b in fields:
    group='legend' if b['id'].startswith('legend-') else 'field'
    groups[group][b['id']]=end['bosses'][b['id']]['clears']
for b in weekly:
    key=b['id']
    record=end['bosses'][key] if b.get('original') else end['weekly'][key+':entry']
    groups['weekly'][key]=record['clears']
for key in duels:
    groups['stygian'][key]=end['stygian'][key+':normal']['clears']
assert all(n>0 for group in groups.values() for n in group.values())
assert sum(map(len,groups.values()))==len(fields)+len(weekly)+len(duels)
graph=read('content/story-graph.json')
quests=graph['quests']
suspended=suspended_stage_returns(graph)
suspended_bosses={b['id'] for b in fields+weekly if b['node'] in suspended}
assert all(m['node'] not in suspended for m in duels.values())
recorded=[q for q in quests if not q.get('legacyOnly')]
inactive={q['id'] for q in recorded if q['hub'] in suspended or q.get('target') in suspended
          or any(step.get('node') in suspended for step in q.get('itinerary',[]))}
assert all(save['story']['quests'][q['id']]['status']=='complete' for q in recorded)
result=dict(seed='remaining-survey-save.json',storyReports=len(recorded),legacyOnly=len(quests)-len(recorded),
            activeStoryReports=len(recorded)-len(inactive),suspendedStoryReports=sorted(inactive),
            activeEncounters={k:len(set(rows)-suspended_bosses) for k,rows in groups.items()},
            suspendedEncounters=sorted(suspended_bosses),
            visits=sum(bool(v) for v in save['story']['visited'].values()),clears=groups)

parser=ArgumentParser(description=__doc__)
parser.add_argument('--current-replays', type=Path, help='Verify a current commission tour and its three separate replays')
parser.add_argument('--output', type=Path, default=Path('evidence/adventure-roster.json'),
                    help='Write the reconciliation separately when retaining the commission replay evidence')
options=parser.parse_args()
if options.current_replays:
    directory=options.current_replays.resolve()
    tour=read(directory/'measured-commission/commission-proof.json')
    narwhal=read(directory/'narwhal/narwhal-weekly-browser.json')
    originals=read(directory/'original-weeklies/original-weekly-expedition-route.json')
    review=read('content/encounter-roster-review.json')
    normal={b['id']:b for b in fields if not b.get('original') and not b['id'].startswith('legend-')}
    reviewed_weekly={b['id']:b for b in weekly if not b.get('original')}
    assert set(normal)=={row for family in review['normal'] for row in family['rows']}
    assert set(reviewed_weekly)=={row for fight in review['weekly'] for row in fight['rows']}
    assert not (set(normal)|set(reviewed_weekly)) & suspended_bosses
    by_target={q['target']:q for q in recorded if q['kind']=='boss' and q['id'] not in inactive}
    scope={by_target[b['storyChallenge']]['id']:('field',b['node'],b['id']) for b in normal.values()}
    scope.update({by_target[b['storyChallenge']]['id']:('weekly',b['node'],b['id'])
                  for b in weekly})
    scope.update({by_target['stygian-'+name]['id']:('stygian',match['node'],name)
                  for name,match in duels.items()})
    assert len(scope)==len(normal)+len(weekly)+len(duels)

    def confirmed(path, before, after):
        seed_bytes=(ROOT/before).read_bytes()
        seed=validate_save(json.loads(seed_bytes))
        finish=validate_save(read(after))
        assert all(finish['story']['quests'][k]==q for k,q in seed['story']['quests'].items()
                   if q['status']=='complete')
        assert path['sourceSha256']==sha256(seed_bytes).hexdigest()
        return seed,finish

    seed, finish=confirmed(tour, 'evidence/northern-gates-save.json',
                           directory/'measured-commission/commission-save.json')
    entries={}
    for row in tour['reports']:
        qid=row['quest']
        kind,node,id=scope[qid]
        assert (row['kind'],row['node'])==(kind,node)
        assert seed['story']['quests'].get(qid,{}).get('status')!='complete'
        assert finish['story']['quests'][qid]['status']=='complete'
        bucket,key={'field':('bosses',id),'weekly':('weekly',id+':entry'),
                    'stygian':('stygian',id+':normal')}[kind]
        previous=seed.get('endgame',{}).get(bucket,{}).get(key,{}).get('clears',0)
        assert finish['endgame'][bucket][key]['clears']==previous+1
        entries[qid]=dict(boss=id,kind=kind,node=node,proof='earnedLv200Tour',**row['battle'])
    assert len(entries)==len(tour['reports'])
    seed, finish=confirmed(narwhal, narwhal['source'], directory/'narwhal/narwhal-complete.json')
    whale='narwhal-weekly-commission'
    assert not narwhal['priorReport'] and narwhal['clearReportRestore']
    assert narwhal['stages']==['outer','swallow','inner','expel','weak']
    assert narwhal['kernelFourCastPhysical'] and narwhal['returnLoss']>0
    assert seed['story']['quests'].get(whale,{}).get('status')!='complete'
    assert finish['story']['quests'][whale]['status']=='complete'
    assert not seed.get('endgame',{}).get('bosses',{}).get('boss-29090101')
    whale_record=finish['endgame']['bosses']['boss-29090101']
    assert whale_record['clears']==1
    entries[whale]=dict(boss=scope[whale][2],kind='weekly',node=scope[whale][1],proof='earnedNarwhalChrome',
                        seconds=round(whale_record['bestTicks']/60,2),phases=narwhal['stages'])

    seed, finish=confirmed(originals, 'work/liyue-fresh-route/inazuma-save.json',
                           directory/'original-weeklies/original-weekly-expedition-save.json')
    standard=read('evidence/standard-campaign-checkpoints.json')['checkpoints']
    assert originals['sourceSha256']==next(row['saveSha256'] for row in standard if row['level']==40)
    for row in originals['clears']:
        qid=row['quest']
        kind,node,id=scope[qid]
        assert (row['id'],row['node'])==(id,node)
        assert seed['story']['quests'].get(qid,{}).get('status')!='complete'
        assert finish['story']['quests'][qid]['status']=='complete' and finish['endgame']['bosses'][id]['clears']==1
        entries[qid]=dict(boss=id,kind=kind,node=node,proof='earnedLv40OriginalWeeklies',
                          **{k:row[k] for k in ('seconds','moves','shuttlesBroken','exposed')})
    assert entries.keys()==scope.keys()
    assert entries['loom-stopped']['exposed'] and entries['loom-stopped']['shuttlesBroken']
    assert len(entries['surveyor-inspection']['moves'])>1
    result['currentCommissionReplay']=dict(
        coverage=dict(Counter(row['kind'] for row in entries.values())),
        sourceSha256={key:proof['sourceSha256'] for key,proof in
                      [('earnedLv200Tour',tour),('earnedNarwhalChrome',narwhal),('earnedLv40OriginalWeeklies',originals)]},
        cases=entries, clearsWithinOneSecond=sorted(q for q,row in entries.items() if row.get('seconds',2)<=1),
        fastClearsScope='Gate, normal input clear and restored report; fast clears can skip mechanic phases.',
    )
    for name,proof in [('current-boss-commission-tour-lua',tour),
                       ('current-narwhal-commission-browser',narwhal),
                       ('earned-original-weeklies-lv40-lua',originals)]:
        write(f'evidence/{name}.json',proof)
write(options.output,result)
print(result['activeEncounters'], result['activeStoryReports'], 'active quest reports')
if 'currentCommissionReplay' in result:
    print(result['currentCommissionReplay']['coverage'], 'commission replays')
