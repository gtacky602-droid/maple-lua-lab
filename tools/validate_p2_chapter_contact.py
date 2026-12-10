"""Choose one contact value on ten seeds and evaluate it on thirty disjoint seeds."""
import argparse
import json
from pathlib import Path
from statistics import mean

from probe_p2_chapter_values import BOSS, NODE, RETREAT_SEEDS, ROOT, native, runtime, trial, write

# The HP-only comparison gave 198.63s at a safer position. Keep its 70,000 HP.
# The range spans 4, 6, 9, 13 and 25 equal contact hits against 268 HP.
CONTACT = (67, 45, 33, 22, 11)
TARGET_WIN_RATE = .70
HOLDOUT = tuple(274019 + 7919*i for i in range(30))
assert set(HOLDOUT).isdisjoint(RETREAT_SEEDS)


def run(core, lua, earned, placement, contact, seeds):
    placement.hp, placement.contactDamage = 70000, contact
    rows = []
    for seed in seeds:
        r = trial(core, lua, earned, seed, 4, 'duo', 'average', native, 'retreat',
                  expected_chief=(70000, contact))
        rows.append({k:r[k] for k in ('seed','result','seconds','bossHp','startingStats',
                                      'damageToBoss','receivedDamage','retreatCues','contact')})
    wins = [r for r in rows if r['result']=='win']
    return {'contactDamage':contact,'wins':len(wins),'trials':len(rows),
            'winTimeMean':mean(r['seconds'] for r in wins) if wins else None,'rows':rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    earned = json.loads((ROOT/'evidence/p2-chapter-control/earned-lv16.json').read_bytes())
    lua, core = runtime(p2_trial=True)
    lua.execute((ROOT/'tools/observe_chapter_contact.lua').read_text(encoding='utf8'))(core)
    placement, = [p for p in core.enemySpawns[NODE].values() if p.id==BOSS]
    train = []
    report = {'fixedHp':70000,'position':'retreat','potions':0,'target':TARGET_WIN_RATE,
              'trainingSeeds':RETREAT_SEEDS,'heldOutSeeds':HOLDOUT,'training':train}
    for damage in CONTACT:
        group = run(core,lua,earned,placement,damage,RETREAT_SEEDS)
        train.append(group)
        write(args.out, report)
        print('training', damage, group['wins'], '/', group['trials'], flush=True)
    # Resolve ties toward higher damage. The holdout result is never used to pick a value.
    winner = min(train,key=lambda g:(abs(g['wins'] - round(TARGET_WIN_RATE*g['trials'])),
                                     -g['contactDamage']))
    report['holdout'] = run(core,lua,earned,placement,winner['contactDamage'],HOLDOUT)
    write(args.out,report)
    print('holdout', winner['contactDamage'],report['holdout']['wins'],'/',len(HOLDOUT),flush=True)


if __name__=='__main__':
    main()
