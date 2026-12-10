"""Replay Sol with attack availability and observed contact chances from earlier fixed-reaction fights."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from replay_surveyor_phase_model import MODEL_SHA, calibrated_loop, with_lua_windows, score
from surveyor_contact_profile import contact_profile


def fit_phase(fight, party, model, tier, phase, target, seeds):
    # An isolated phase, intact from its first cast, supplies an estimate of
    # the attack opportunity curve. No random death truncates these 30 seconds.
    phase_model = dict(model, hp=1000000, rotation=model['phaseOrders'][phase], phaseThresholds=[],
                       measureDamage=True, controlledContactOnly=True)
    seconds = 30
    estimates = []
    for i in range(101):
        uptime = i/100
        damage = sum(fight(seed, party, dict(phase_model, uptime=uptime), tier,
                           no_damage=True, cap=seconds)['bossDamage'] for seed in seeds)
        estimates.append({'uptime': uptime, 'dps': damage/(seconds*len(seeds))})
    best = min(estimates, key=lambda estimate: abs(estimate['dps']-target))
    return {'targetDps':target, 'nearest':best, 'seconds':seconds,
            'rangeDps':[min(r['dps'] for r in estimates),max(r['dps'] for r in estimates)]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ('sol', 'game', 'opening_model', 'training', 'out'):
        cli.add_argument(key, type=Path)
    cli.add_argument('--runs', type=int, default=1000)
    args = cli.parse_args()
    sys.path.insert(0, str(args.sol.resolve()))
    import simulate as sol
    import sync_fixtures as sync
    normalized = (args.sol/'simulate.py').read_text(encoding='utf8').encode()
    assert hashlib.sha256(normalized).hexdigest() == MODEL_SHA
    read = lambda path: json.loads(path.read_bytes())
    opening = read(args.opening_model)
    assert opening['modelSourceSha256'] == MODEL_SHA
    source = read(args.sol/'results.json')
    boss_id = 'original-tide-surveyor'
    sync.ROOT = str(args.game.resolve())
    base = sol.boss_enemy(next(b for b in sync.weekly_bosses() if b['id']==boss_id),
                          source['boss_overrides']['P2']['weekly|'+boss_id])
    spec = next(b for b in read(args.game/'content/weekly-boss-spawns.json')['weeklyBosses'] if b['id']==boss_id)
    full = with_lua_windows(base, spec, opening['actualWarnings'])
    party = sol.party_for(30, 'standard', 'duo', source['p2_rules'])
    assert [(a['atk'], a['maxhp']) for a in party] == [(153,426),(93,390)]
    fight = calibrated_loop(sol)
    for seed in (123,124,125):
        for tier in ('average','skilled'):
            assert fight(seed,party,base,sol.A['skill_tiers'][tier]) == sol.fight(seed,party,base,sol.A['skill_tiers'][tier])
    profiles, fits, groups = {}, {}, {}
    for lag in (0,15,30):
        label = str(lag)
        profile = contact_profile(args.training, opening['actualWarnings'], lag)
        profiles[label] = profile
        model = dict(full, screenClock=True, inputLag=lag, controlledContactOnly=True)
        phases = {key:fit_phase(fight, party, model, sol.A['skill_tiers']['average'], int(key), row['dps'],
                                profile['fixedReactionTrainingSeeds']) for key,row in profile['phases'].items()}
        fits[label] = phases
        opening_uptime = opening['openingFit'][label]['closest']['uptime']
        phase_uptime = {key: row['nearest']['uptime'] for key,row in phases.items()}
        for name,tier,hp in [('regular-60000','average',60000),('regular-80000','average',80000),('expert-60000','skilled',60000)]:
            first = sol.condition_seed('surveyor-p2-phase-comparison|'+tier)
            entry = groups.setdefault(name, {}).setdefault(label, {})
            for variant, extra in [('contactOnly', {}), ('phaseUptime', {'phaseUptime':phase_uptime})]:
                enemy = dict(model, hp=hp, uptime=opening_uptime, contactRates=profile['contacts'], **extra)
                trials = [fight(first*1000003+i, party, enemy, sol.A['skill_tiers'][tier]) for i in range(args.runs)]
                entry[variant] = {**score(trials),'lastMoveOrTimeout':dict(Counter(r['cause'] for r in trials if not r['win']))}
    result = {'modelSourceSha256':MODEL_SHA, 'openingModelSha256':hashlib.sha256(args.opening_model.read_bytes()).hexdigest(),
              'training':profiles, 'phaseFits':fits, 'conditions':groups}
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n',encoding='utf8')
    print({key: [(lag, row['phaseUptime']['wins']) for lag,row in g.items()] for key,g in groups.items()})


if __name__ == '__main__':
    main()
