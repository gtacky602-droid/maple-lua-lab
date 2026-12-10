"""Extract contact opportunities from the actual, fixed-reaction Surveyor Web fights."""
from collections import Counter
import gzip
import json
from pathlib import Path

from compare_surveyor_percast import phase_output


def active_slots(warnings):
    return {move: sorted({(z['tick'], z['stop']) for z in zones})
            for move, zones in warnings.items()}


def contact_profile(directory, warnings, lag):
    slots = active_slots(warnings)
    counts = {}
    damage = Counter()
    time = Counter()
    phase_visits = Counter()
    trial_seeds = set()
    trials = 0
    for reaction in (15, 24):
        with gzip.open(Path(directory) / f'r{reaction}-d{lag}.jsonl.gz', 'rt', encoding='utf8') as stream:
            for record in map(json.loads, stream):
                r = record['result']
                assert record['skill'] == 'regular' and record['setup']['bossHp'] == 60000
                assert (r['reaction'], r['lag']) == (reaction, lag)
                trials += 1
                trial_seeds.add(record['seed'])
                phase = 0
                matched = set()
                for i, (tick, move, _) in enumerate(r['phases']):
                    if move not in slots:
                        continue
                    if move == 'TS04':
                        phase = 1
                    elif move == 'TS07':
                        phase = 2
                    stop = r['phases'][i+1][0] if i+1 < len(r['phases']) else r['elapsedTicks']
                    for slot, (start, end) in enumerate(slots[move]):
                        # The first observation of a live cast comes on the
                        # three-tick sampling grid. Earliest contact may be
                        # three ticks before the tick inferred from that frame.
                        window = range(tick+start-3, min(tick+end+1, stop+1))
                        if not window:
                            continue
                        found = [(j,h) for j,h in enumerate(r['hurtEvents'])
                                 if h['sourceSkill'] == move and round(h['t']*60) in window]
                        assert len(found) <= 1
                        # Ignore partially observed windows without contact.
                        if not found and stop < tick+end-3:
                            continue
                        key = f'{phase}/{move}/{slot}'
                        row = counts.setdefault(key, {'opportunities': 0, 'hits': 0, 'damage': Counter()})
                        row['opportunities'] += 1
                        if found:
                            j,h = found[0]
                            assert j not in matched
                            matched.add(j)
                            row['hits'] += 1
                            row['damage'][h['amount']] += 1
                assert len(matched) == len(r['hurtEvents']), (record['seed'], set(range(len(r['hurtEvents'])))-matched)
                for idx, key in enumerate(('meter', 'pendulum', 'drain')):
                    section = phase_output(r).get(key)
                    if section:
                        time[idx] += section['seconds']
                        phase_visits[idx] += 1
                        damage[idx] += sum(section['damageBySkill'].values())
    assert trials == 8 and len(trial_seeds) == 4
    return {'fixedReactionTrainingSeeds': sorted(trial_seeds), 'trials': trials,
            'contacts': counts, 'phases': {str(i): {'fights': phase_visits[i], 'seconds': round(seconds,3),
                                                     'damage': damage[i], 'dps': damage[i]/seconds}
                                          for i, seconds in time.items()}}
