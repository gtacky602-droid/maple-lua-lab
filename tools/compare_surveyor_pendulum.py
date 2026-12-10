"""Compare two Surveyor input policies on identical Web fights through their natural endpoints."""
import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median


def load_rows(path):
    with gzip.open(path, 'rt', encoding='utf8') as stream:
        records = [json.loads(line) for line in stream]
    assert len(records) == len({r['seed'] for r in records}) == 4
    return {r['seed']: r for r in records}


def combat_until(result, end):
    hits = Counter(e['sourceSkill'] for e in result['hurtEvents'] if e['t'] <= end)
    damage = Counter()
    for event in result['damageEvents']:
        if event['at'] <= end and event['target'] == 99000001:
            damage[f"{event['actor']}/{event['skill']}"] += event['amount']
    return {'hits': hits, 'outgoingDpsBySkill': {k: round(v/end, 3) for k,v in damage.items()}}


def stats(result):
    end = result['elapsedTicks']/60
    last = result['deathCause'] or {}
    return {'outcome': result['outcome'], 'seconds': end,
            'bossHp': result['bossHp'], 'actorHp': result['actorHp'],
            'lastDamageFrom': (last.get('lastObservedHurt') or {}).get('sourceSkill'),
            **combat_until(result, end)}


def compare(parent, candidate, reaction, lag):
    assert parent['seed'] == candidate['seed']
    for key in ('gameBuild', 'setup', 'variant', 'boss', 'skill'):
        assert parent[key] == candidate[key]
    for record in (parent, candidate):
        assert record['setup']['bossHp'] == 60000
        assert (record['result']['reaction'], record['result']['lag']) == (reaction, lag)
    old_sources, new_sources = parent['sources'], candidate['sources']
    assert old_sources.keys() == new_sources.keys()
    assert {k for k in old_sources if old_sources[k] != new_sources[k]} == {'policy/web_boss_driver.js'}
    a, b = parent['result'], candidate['result']
    for item in b['swingLog']:
        assert item['outlines'] and item['heading'] in (-1, 1)
        assert item['decision'] >= item['firstScreen'] + reaction
        if item['firstWalk'] is not None:
            assert item['firstWalk'] >= item['decision']
            assert item['firstArrival'] == item['firstWalk'] + lag
    cap = min(a['elapsedTicks'], b['elapsedTicks'])/60
    return {'seed': parent['seed'], 'outlinesRead': len(b['swingLog']),
            'commonSeconds': cap, 'before': stats(a), 'after': stats(b),
            'commonBefore': combat_until(a,cap), 'commonAfter': combat_until(b,cap)}


def summary(pairs, side):
    stats = [p[side] for p in pairs]
    common = 'commonBefore' if side == 'before' else 'commonAfter'
    outcomes = Counter(s['outcome'] for s in stats)
    times = defaultdict(list)
    for s in stats:
        times[s['outcome']].append(s['seconds'])
    return {'outcomes': outcomes, 'allMedianSecondsByOutcome': {k: median(v) for k,v in times.items()},
            'winsPast480': sum(t > 480 for t in times['win']),
            'hitsAtCommonTime': sum((Counter(p[common]['hits']) for p in pairs), Counter())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('base', type=Path)
    p.add_argument('candidate', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    matrix = []
    for reaction in (15, 24):
        for lag in (0, 15, 30):
            name = f'r{reaction}-d{lag}.jsonl.gz'
            old = load_rows(args.base / name)
            new = load_rows(args.candidate / name)
            assert old.keys() == new.keys()
            rows = [compare(old[seed], new[seed], reaction, lag) for seed in sorted(old)]
            matrix.append({'reaction': reaction, 'lag': lag, 'pairs': rows,
                           'before': summary(rows, 'before'), 'after': summary(rows, 'after')})
    all_pairs = [row for case in matrix for row in case['pairs']]
    report = {'before': summary(all_pairs, 'before'), 'after': summary(all_pairs, 'after'), 'conditions': matrix}
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf8')
    print({key: report[key] for key in ('before', 'after')})


if __name__ == '__main__':
    main()
