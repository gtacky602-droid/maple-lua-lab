"""Repeat the nine later duo baselines with a verified starter-HP fixture."""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def replay(task):
    directory, parameters = task
    sys.path.insert(0, directory)
    import simulate
    return simulate.task_boss(parameters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    directory = str(args.model.resolve())
    sys.path.insert(0, directory)
    import simulate

    original = json.loads((args.model/'results.json').read_bytes())
    assert original['fixtures_sha256_12'] == '9f4ba84e6978'
    assert original['runs_per_condition'] == 1000
    for who in ('ayaka', 'wanderer'):
        assert simulate.FX['companions'][who]['flower_hp'] == 10
    old = {r['id']: r for r in original['bosses']}
    tasks = []
    for task in simulate.boss_tasks('P2', original['p2_rules'], original['boss_overrides']['P2'], 1000):
        _, layer, boss, _, skill, gear, party, _, _, potions = task
        if (skill, gear, party, potions) == ('average', 'standard', 'duo', False) and simulate.boss_level(layer, boss) >= 40:
            tasks.append((directory, task))
    assert len(tasks) == 9
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        rows = []
        for result in pool.map(replay, tasks):
            baseline = old[result['id']]
            assert baseline['boss_hp'] == result['boss_hp'] and baseline['traveler_hp'] == result['traveler_hp']
            keys = ('runs','win_rate','win_time_mean','timeout_rate','death_causes')
            rows.append({'id': result['id'], 'name': result['name'], 'level':result['level'],
                         'baseline': {k:baseline[k] for k in keys},
                         'corrected': {k:result[k] for k in keys}})
            print(result['name'], baseline['win_rate'], result['win_rate'], flush=True)
    report = {'baselineRun': original['run_id'], 'correctedFixture': simulate.fixtures_sha(),
              'skill':'average', 'gear':'standard', 'party':'duo', 'potions':False, 'rows':rows}
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
