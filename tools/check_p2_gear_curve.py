"""Rebuild Sol's assumed gear in both Web Lua VMs, then compare the actor sheets."""
import argparse
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

from measure_p2_boss_web import equip
from experience import LEVELS
from runtime import runtime

ROOT = Path(__file__).resolve().parents[1]
STAT_FIELDS = {
    'maxhp': 'maxhp', 'atk': 'atk', 'crit': 'critRate',
    'crit_dmg': 'critDamageBonus', 'element_bonus': 'elementBonus',
    'normal_bonus': 'normalBonus', 'skill_bonus': 'skillBonus',
}


def items_for(model, gear, level):
    if not gear.get('artifact_from_level') or level < gear['artifact_from_level']:
        return None
    rarity = model.pick(gear['rarity_by_level'], level)
    cap = model.FX['artifacts']['caps'][str(rarity)]
    enhance = cap if gear['enhance'] == 'max' else min(cap, gear['enhance'])
    return (min(220, level + gear['item_level_offset']), rarity, enhance, len(gear['slots']))


def prepare(vm, model, weapons, level, gear_name):
    lua, core = vm
    state = core.new(12)
    core.action(state, 'story_start')
    core.grantExp(state, LEVELS[level - 1]['maple_reference_total_exp_to_reach'], 'quest')
    assert state.progression.level == level
    state.mora = 5_000_000
    who = model.pick(model.A['companion_by_level'], level)
    sword = model.pick(model.A['sword_by_level'], level)
    ally_weapon = model.FX['companions'][who]['weapon']
    for ident in (ally_weapon, sword):
        quest = weapons[ident].get('quest')
        if quest:
            state.story.quests[quest] = lua.table_from({'status':'complete','cycles':1,'count':4})
    core.action(state, 'story_select_joined:' + weapons[ally_weapon]['quest'])
    assert (state.companion or 'amber') == who, (level, state.companion, who)
    core.action(state, 'weapon_equip:traveler:' + sword)
    gear = model.A['gear_tiers'][gear_name]
    tier = min(5, level // 4) if gear_name == 'standard' and level < 20 else gear['weapon_tier']
    for owner, ident, target in [('traveler', sword, tier), (who, ally_weapon, 5 if gear_name == 'ahead' else 0)]:
        for _ in range(target):
            core.action(state, 'weapon_upgrade:' + ident)
        assert core.equippedWeapon(state, owner) == ident
        assert (state.weapons.upgrades[ident] or 0) == target
    equip(state, core, lua, 1, items_for(model, gear, level))
    if model.A['companion_gear'][gear_name] == 'standard_artifacts':
        equip(state, core, lua, 2, items_for(model, model.A['gear_tiers']['standard'], level))
    core.refreshArtifactStats(state, True)
    return who, state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--expect-differences', type=int, default=0)
    args = parser.parse_args()
    sys.path.insert(0, str(args.model.resolve()))
    import simulate as model

    result = json.loads((args.model / 'results.json').read_bytes())
    # Keep the proposed gear rules from the published beta run when testing a
    # repaired model checkout. Record the live fixture hash separately.
    assert result['fixtures_sha256_12'] == '9f4ba84e6978'
    weapons = {row['id']: row for row in json.loads((ROOT/'content/weapon-settings.json').read_bytes())['items']}
    rows, deviations = [], []
    for label, trial, rules in [('standard', False, model.CURRENT_RULES), ('P2', True, result['p2_rules'])]:
        vm = runtime(p2_trial=trial)
        for level in range(1, 81):
            for gear in model.GEARS:
                who, state = prepare(vm, model, weapons, level, gear)
                for index, name in enumerate(('traveler', 'companion'), start=1):
                    actor = state.actors[index]
                    expected = model.build_stats(level, gear, name, rules, companion=who)
                    actual = {key: actor[field] for key, field in STAT_FIELDS.items()}
                    row = dict(version=label, level=level, gear=gear, actor=expected['who'], actual=actual)
                    for field, measured in actual.items():
                        if not math.isclose(measured, expected[field], rel_tol=0, abs_tol=1e-10):
                            deviations.append({**{k:v for k,v in row.items() if k!='actual'},'field':field,
                                               'expected':expected[field],'actual':measured})
                    rows.append(row)
    report = {'run': result['run_id'], 'ruleSourceFixtures': result['fixtures_sha256_12'],
              'fixtures': model.fixtures_sha(),
              'modelSha256': hashlib.sha256((args.model/'simulate.py').read_bytes()).hexdigest(),
              'fields': list(STAT_FIELDS), 'rows':rows, 'deviations':deviations}
    args.out.write_bytes(gzip.compress((json.dumps(report, ensure_ascii=False, separators=(',',':'))+'\n').encode(),mtime=0))
    print(len(rows), 'actor sheets;', len(rows)*len(STAT_FIELDS), 'comparisons;', len(deviations), 'differences')
    for row in deviations[:8]:
        print(row)
    assert len(deviations) == args.expect_differences, (len(deviations), args.expect_differences)


if __name__ == '__main__':
    main()
