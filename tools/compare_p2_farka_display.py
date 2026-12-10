"""Reconcile full Farka battles with the old warning and the R510 locked opening."""
import argparse
import gzip
import json
from collections import Counter
from pathlib import Path


def outcome(r):
    end = r['terminalState']
    if r['outcome'] == 'win':
        assert r['bossHp'] == 0 or end['status'] == 'clear'
        return 'win'
    if end['returns'] > end['initialReturns'] or max(r['actorHp']) == 0:
        return 'defeat'
    if end['status'] == 'failed' and end['remaining'] <= 0:
        return 'game-timeout'
    if r['outcome'] == 'timeout':
        return 'observation-cutoff'
    raise ValueError(end)


def observed(record, cap):
    result = record['result']
    start = result['responseLog'][0]
    display = record['farkaDisplay']['version']
    assert start['move'] == 'FK01' and start['firstActive'] == 147
    assert start['forecast'] == (display == 'r510')
    assert start['cue'] == (33 if display == 'r510' else 99)
    assert start['delivered'] == start['due']
    timing = result['timingProfile']
    assert start['delivered']-start['cue'] == timing['reaction']+timing['delay']
    contacts = [e for e in result['hurtEvents'] if e['sourceSkill'] == 'FK01']
    first_hit = {str(actor): any(round(e['t']*60) == 147 and e['actor'] == actor for e in contacts)
                 for actor in (1, 2)}
    hurt = Counter(e['sourceSkill'] for e in result['hurtEvents'])
    damage = Counter()
    for event in result['damageEvents']:
        if event['at'] <= cap and event['target'] == record['setup']['entity']:
            damage[f"{event['actor']}/{event['skill']}"] += event['amount']
    return {'result': outcome(result), 'seconds': result['elapsedTicks']/60, 'bossHp': result['bossHp'],
            'endingDisplayedHp': result['actorHp'], 'terminal': result['terminalState'],
            'firstCue': start, 'firstContact147': first_hit, 'lastHurt': (result['hurtEvents'] or [None])[-1],
            'receivedBySkill': hurt, 'damageBySkillThroughCommonTime': damage}


def report(root):
    all_sets = {}
    for display in ('frozen','r510'):
        cases = {}
        for path in (root/display).glob('*/*.json.gz'):
            record = json.loads(gzip.decompress(path.read_bytes()))
            result = record['result']
            assert record['farkaDisplay']['version'] == display and result['bossId'] == 'farka'
            assert result['skill'] == 'expert' and result['gear'] == 'ahead' and result['party'] == 'ayaka'
            assert record['setup']['actors'] == [[380,677],[162,548]]
            assert result['opening']['bossHp'] == 259700 and record['setup']['limit'] == 240
            t = result['timingProfile']
            key = (result['seed'],t['reaction'],t['delay'])
            assert key not in cases
            cases[key] = record
        all_sets[display] = cases
    old, new = all_sets['frozen'], all_sets['r510']
    expected = {(222497079,r,d) for r in (15,24) for d in (0,15,30)}
    expected |= {(88661777,15,0),(88661777,24,30)}
    assert old.keys() == new.keys() == expected
    rows = []
    for seed, reaction, lag in sorted(old):
        a,b = (source[seed,reaction,lag] for source in (old,new))
        for key in ('setup','proposal','sourceSha256','driverSha256','capSeconds'):
            assert a[key] == b[key]
        common = min(r['result']['elapsedTicks'] for r in (a,b))/60
        rows.append({'seed': seed, 'reaction': reaction, 'lag': lag, 'commonSeconds': common,
                     'frozen': observed(a,common), 'r510': observed(b,common)})
    return {'cases': rows, 'outcomes': {k: dict(Counter(r[k]['result'] for r in rows)) for k in all_sets}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    result = report(args.root)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(result['outcomes'])
