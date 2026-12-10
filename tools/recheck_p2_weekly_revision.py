"""Replay one weekly boss through the original model using a specified game revision."""
import argparse
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from recheck_p2_starter_flowers import replay

ROOT = Path(__file__).resolve().parents[1]


def read(root, name):
    return json.loads((root/'content'/name).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--boss', default='original-tide-surveyor')
    args = parser.parse_args()
    directory = str(args.model.resolve())
    sys.path.insert(0,directory)
    import simulate as model
    import sync_fixtures as sync

    original = json.loads((args.model/'results.json').read_bytes())
    assert model.fixtures_sha() == original['fixtures_sha256_12'] == '9f4ba84e6978'
    sync.ROOT = str(args.source.resolve())
    old = {b['id']:b for b in model.FX['weekly_bosses']}
    now = {b['id']:b for b in sync.weekly_bosses()}
    assert old.keys()==now.keys()
    changed = [i for i in now if old[i]['moves']!=now[i]['moves']]
    assert args.boss in changed, (args.boss, changed)
    boss = now[args.boss]
    before = old[args.boss]
    assert all(boss[k]==before[k] for k in ('id','hp','level','max_hit','resist','rotation','uptime'))
    expected = {r['id']:r for r in original['bosses']}
    parameters = [(directory,('P2','weekly',boss,original['boss_overrides']['P2']['weekly|'+boss['id']],
                   skill,gear,party,original['p2_rules'],1000,False))
                  for skill in model.SKILLS for gear in model.GEARS for party in model.PARTIES]
    with ProcessPoolExecutor(max_workers=2) as pool:
        compared = []
        for row in pool.map(replay,parameters):
            prior = expected[row['id']]
            fields = ('runs','win_rate','win_time_mean','timeout_rate','time_mean')
            compared.append({'id':row['id'],'skill':row['skill'],'gear':row['gear'],'party':row['party'],
                             'original':{k:prior[k] for k in fields},'updated':{k:row[k] for k in fields}})
    def proposed(section):
        data = json.loads((args.model/'proposed-values.json').read_bytes())
        return {r['id']:r for r in data[section]}
    weekly_values,stygian_values = proposed('weekly_bosses'),proposed('stygian_bosses')
    weekly = [{'id':b['id'],'name':b['name'],'level':b['level'],'hasP2':b['id'] in weekly_values}
              for b in read(args.source,'weekly-boss-spawns.json')['weeklyBosses']]
    stygian = [{'id':k+':'+m['id'],'name':b['name'],'level':m['level'],'hasP2':k+':'+m['id'] in stygian_values}
               for k,b in read(args.source,'stygian-matches.json')['matches'].items() for m in b['modes']]
    assert {r['id'] for r in weekly if r['hasP2']}==set(weekly_values)
    assert {r['id'] for r in stygian if r['hasP2']}==set(stygian_values)
    report = {'originalRun':original['run_id'],'currentSourceSha256':{
        n:hashlib.sha256((args.source/'content'/n).read_bytes()).hexdigest()
        for n in ('weekly-boss-spawns.json','stygian-matches.json')},
        'weekly':weekly,'stygianModes':stygian,'changedBoss':boss['id'],'allChangedBosses':changed,
        'changedMoves':[{ 'id':new['id'],'before':prior['impacts'],'updated':new['impacts']}
                        for new in boss['moves'] for prior in before['moves']
                        if new['id']==prior['id'] and new!=prior],'replayed':compared}
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print([(x['skill'],x['original']['win_rate'],x['updated']['win_rate'],x['updated']['win_time_mean'])
           for x in compared if x['gear']=='standard' and x['party']=='duo'])


if __name__=='__main__':
    main()
