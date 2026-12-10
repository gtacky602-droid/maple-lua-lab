"""Re-run Sol's original fight() with different contact opportunities for the chapter boss."""
import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import statistics
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path, help='simulation-beta-v1 from 3f2245b1')
    parser.add_argument('controls', type=Path, help='real chapter controller measurement JSON')
    parser.add_argument('--out', type=Path, required=True)
    args=parser.parse_args()
    sys.dont_write_bytecode=True
    source=args.model/'simulate.py'
    module=importlib.util.spec_from_file_location('beta_reference',source)
    sim=importlib.util.module_from_spec(module)
    module.loader.exec_module(sim)
    model_report=json.loads((args.model/'results.json').read_bytes())
    proposed=json.loads((args.model/'proposed-values.json').read_bytes())
    rules=model_report['p2_rules']
    chief=next(q for q in sim.FX['chapter_bosses'] if q['id']=='mond-watchtower-1')
    row=next(q for q in proposed['chapter_bosses'] if q['id']==chief['id'])
    enemy=sim.boss_enemy(chief,row['P2'])
    crew=sim.party_for(row['level_used'],'standard','duo',rules)
    actual=json.loads(args.controls.read_bytes())
    checks=[]
    for skill in ('beginner','average'):
        original=sim.A['skill_tiers'][skill]
        key='boss|P2|chapter|mond-watchtower-1|'+skill+'|standard|duo'
        inputs=[('original',original['contact_fraction']),('out-of-reach',0),('in-reach',1)]
        for position in ('close','floor720'):
            training=[r['contact'] for r in actual['rows'] if r['seed'] in actual['seedList'][:3]
                      and r['skill']==skill and r['position']==position and r['weaponTier']==4
                      and r['party']=='duo']
            occupancy=sum(r['inRangeFrames'] for r in training)/sum(r['combatFrames'] for r in training)
            inputs.append((position+'-training-occupancy',occupancy))
        for label, fraction in inputs:
            options=dict(original,contact_fraction=fraction)
            result=sim.summarise(sim.run_condition(key,crew,enemy,options,1000))
            if skill=='average' and label=='original':
                assert result['win_rate']==row['P2']['win_rate']
                assert result['win_time_mean']==row['P2']['win_time_mean']
            checks.append(dict(skill=skill,contact=label,fraction=fraction,**result))
    samples={}
    for skill in ('beginner','average'):
        for position in sorted({r['position'] for r in actual['rows']}):
            runs=[r for r in actual['rows'] if r['skill']==skill and r['position']==position
                  and r['weaponTier']==4 and r['party']=='duo']
            if not runs: continue
            wins=[r for r in runs if r['bossHp']==0]
            test=[r for r in runs if r['seed'] in actual['seedList'][3:]]
            test_wins=[r for r in test if r['bossHp']==0]
            samples[f'{skill}/{position}']=dict(trials=len(runs),wins=len(wins),
                meanWinSeconds=round(statistics.mean(r['seconds'] for r in wins),3) if wins else None,
                heldOutSeeds=[r['seed'] for r in test],
                heldOutWins=len(test_wins),
                heldOutWinSeconds=[r['seconds'] for r in test_wins],
                meanHitsToTraveler=round(statistics.mean(sum(v for k,v in r['receivedDamage'].items()
                  if k.startswith('1/'))/row['P2']['contactDamage'] for r in runs),3),
                statuses=[r['result'] for r in runs])
    receipt=dict(modelRun=model_report['run_id'],modelSourceSha256=sha256(source.read_bytes()).hexdigest(),
        controlsSha256=sha256(args.controls.read_bytes()).hexdigest(),
        change='Replay the same 1000 model seeds. Compare default, contact opportunity 0/1, and time in range measured on the first three Web seeds by position. Occupancy is a proxy for opportunity, not the conditional probability of being hit after a warning. The final two Web seeds are held out.',
        model=checks,web=samples)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print([(r['skill'],r['contact'],r['win_rate'],r['win_time_mean']) for r in checks],samples)

if __name__=='__main__':
    main()
