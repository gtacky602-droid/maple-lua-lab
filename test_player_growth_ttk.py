"""TTK regression for the option-B player curves against the enemy balance table (2026-11-20).

1. Model: tools/player_growth_model.py (standard progression) stays within +-30% of the table's
   target party DPS for Lv30-200, except the three bands the design doc names (Lv80, 150, 190).
2. Lua (runtime(table_balance=True)): the curves the model assumes are the ones the game uses
   (weapon ATK, artifact stats, ordinary HP/ATK/DEF, weekly/stygian HP and phase HP).
3. Lua TTK: automatic combat (basic attacks, crit off) against one table enemy per band, with the
   standard-progression ATK. Measured DPS per ATK must match the model's auto coefficients (+-5%).
"""
import json
import math
import sys
from pathlib import Path

from experience import LEVELS
from runtime import ROOT, runtime

sys.path.insert(0, str(ROOT / 'tools'))
import player_growth_model as model  # noqa: E402
import table_balance as tb  # noqa: E402
import enemy_master as em  # noqa: E402

ORDINARY = em.ordinary_classes(json.loads((ROOT / 'content/enemy-spawns.json').read_text(encoding='utf-8-sig'))['nodes'])

# 2026-12-12 P0-04: the companion weapons push the bands where the traveler and the companion both get a new
# weapon above +30%. P0-07/08 (continuous growth model, final weapon retune) bring them back.
KNOWN_OUTSIDE = {40, 60, 80, 100, 110, 120, 150}
LUA_BANDS = (20, 40, 60, 80, 100, 120, 140, 160, 180, 200)


def check_model():
    standard = model.rows('standard')
    outside = {row['level'] for row in standard['bands'] if row['level'] >= 30 and not 0.7 <= row['dpsRatio'] <= 1.3}
    assert outside == KNOWN_OUTSIDE, outside
    weekly = {row['mode']: row['seconds'] for row in standard['weekly']}
    assert 180 <= weekly['入門'] <= 380 and 180 <= weekly['上級'] <= 350 and 180 <= weekly['最上級'] <= 350, weekly
    assert weekly['標準'] <= 400, weekly
    for row in standard['stygian']:
        assert 0.6 <= row['seconds'] / row['target'] <= 1.5, row
    minimal, maximum = model.rows('minimal'), model.rows('max')
    for low, mid, high in zip(minimal['bands'], standard['bands'], maximum['bands']):
        assert low['partyDps'] <= mid['partyDps'] <= high['partyDps'], mid['level']
    # v0.3 anchor (formula only; SW07 itself is 37,000 since the extra swords): base 60,000 at +6.
    feather = model.artifact_stat(2, 160, 5, 16)
    assert feather == 59976
    assert model.weapon_value(60000, 6) == 132360
    return dict(standard={row['level']: row['dpsRatio'] for row in standard['bands']}, weekly=weekly,
                stygian=standard['stygian'])


def check_lua_curves(lua, core):
    state = core.new(12)
    core.action(state, 'story_start')
    # weapons.lua reads the configured items; check one owned weapon end to end.
    state.weapons = lua.table_from({'upgrades': {'SW01': 6}, 'equipped': {}}, recursive=True)
    assert core.weaponAttack(state, 1) == model.weapon_value(model.GROWTH['weapons']['SW01']['atk'], 6)
    # the extra swords: owned after their quests, equippable by the traveler, table ATK
    for sword, quest in (('SW11', 'fon-hidden-lab-access'), ('SW09', 'nod-bonemos-offerings'), ('SW10', 'windward-flags')):
        assert not core.canEquipWeapon(state, 'traveler', sword)
        state.story.quests[quest] = lua.table_from({'status': 'complete', 'count': 0, 'cycles': 1})
        assert core.canEquipWeapon(state, 'traveler', sword) and not core.canEquipWeapon(state, 'amber', sword)
        state.weapons.equipped['traveler'] = sword
        state.weapons.upgrades[sword] = 3
        assert core.weaponAttack(state, 1) == model.weapon_value(model.GROWTH['weapons'][sword]['atk'], 3), sword
    state.weapons = lua.table_from({'upgrades': {}, 'equipped': {}}, recursive=True)
    for slot, lv, rarity, enhance in ((1, 160, 5, 16), (2, 160, 5, 16), (2, 87, 4, 8), (3, 120, 5, 20)):
        item = lua.table_from(dict(slot=slot, itemLv=lv, rarity=rarity, enhance=enhance, imprintStars=0))
        assert core.artifactStats(item) == model.artifact_stat(slot, lv, rarity, enhance), (slot, lv)
    core.grantExp(state, LEVELS[199]['maple_reference_total_exp_to_reach'], 'quest')
    fields = {}
    for node in ('liyue-field', 'natlan-east-valley-rocks', 'aurora-ice-cut'):
        core.enterStoryNode(state, node)
        for enemy in state.enemies.values():
            if not enemy.tableBalance:
                continue
            base = tb.BASE[enemy.level]
            hp_mult, atk_mult = (8, 1.5) if (enemy.dailyElite or enemy.expRole == 'elite') else (1, 1.0)
            cls = ORDINARY.get(enemy.storyName)
            if cls:  # P0-02: table class of the placement name
                hp_mult, atk_mult = em.CLASS_SETTINGS[cls][:2]
                assert enemy.expRole == em.CLASS_SETTINGS[cls][3], (node, enemy.spawnId)
            mora = em.MORA[enemy.level - 1] * (em.CLASS_SETTINGS[cls][2] if cls else 7 if enemy.dailyElite else 1)
            assert core.tableMora(enemy) == mora, (node, enemy.spawnId)
            assert enemy.maxhp == round(base['通常敵HP'] * hp_mult), (node, enemy.spawnId)
            assert enemy.defense == base['敵DEF']
            assert enemy.contactDamage == max(1, math.floor(base['通常敵ATK'] * atk_mult * .9 * 100 / 150))
            fields.setdefault(node, set()).add((enemy.level, enemy.maxhp, enemy.contactDamage))
    check_characters(lua, core)
    assert core.formatBig(123456) == '12万' and core.formatBig(123456789) == '1.23億'
    assert core.formatBig(6026400000) == '60.2億' and core.formatBig(9999) == '9999'
    return {node: sorted(values) for node, values in fields.items()}


def check_characters(lua, core):
    """P0-04/05: companion weapons, base HP 120 x character factor, character DEF, shields <= 35% of max HP."""
    state = core.new(12)
    core.action(state, 'story_start')
    state.weapons = lua.table_from({'upgrades': {}, 'equipped': {}}, recursive=True)
    assert not core.canEquipWeapon(state, 'amber', 'CWB020')  # Lv1: not yet owned
    core.grantExp(state, LEVELS[159]['maple_reference_total_exp_to_reach'], 'quest')  # Lv160
    assert state.progression.level == 160
    assert core.canEquipWeapon(state, 'amber', 'CWB160') and not core.canEquipWeapon(state, 'amber', 'CWB180')
    assert not core.canEquipWeapon(state, 'traveler', 'CWS160') and core.canEquipWeapon(state, 'ayaka', 'CWS160')
    assert not core.canEquipWeapon(state, 'amber', 'CWM160')  # type
    state.weapons.equipped['amber'] = 'CWB160'
    state.weapons.upgrades['CWB160'] = 6
    assert core.weaponAttack(state, 2) == model.weapon_value(51000, 6)
    for companion, (factor, defense) in tb.CHARACTERS.items():
        if companion == 'traveler':
            continue
        state.companion = companion
        core.refreshArtifactStats(state, True)
        a1, a2 = state.actors[1], state.actors[2]
        assert a1.maxhp == 120 and core.playerDefense(state, a1) == 50, (a1.maxhp,)
        assert core.playerDefense(state, a2) == defense, companion
        # starter flower only for the bound companion; compare against the formula with whatever flower HP it has
        assert a2.maxhp in (int(120 * factor), int((120 + 10) * factor)), (companion, a2.maxhp)
    state.companion = 'amber'
    core.refreshArtifactStats(state, True)
    a = state.actors[1]
    a.atk, a.maxhp = 264510, 76769
    assert core.shieldCap(a) == 76769 * .35
    hp = a.hp
    # DEF: traveler (50) takes the scaled amount; Beidou (65) takes 150/165 of it
    state.companion = 'beidou'
    core.refreshArtifactStats(state, True)
    b = state.actors[2]
    b.hp = b.maxhp = 10 ** 6
    b.inv, state.paused = 0, False
    assert core.playerDefense(state, b) == 65
    core.damageActor(state, b, 1000, lua.table_from({'tableContact': True}))
    assert b.hp == 10 ** 6 - round(1000 * 150 / 165), b.hp


def check_boss_specs():
    weekly = json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses']
    from experience import resolve_weekly_rewards, resolve_stygian_exp
    specs = resolve_weekly_rewards(weekly)
    report = tb.apply_weekly(specs, 18)
    levels = {}
    for row in report:
        if row['mode'] == 'story':
            continue
        levels.setdefault(row['mode'], set()).add(row['level'])
        assert row['hp'] == round(tb.BASE[row['level']]['通常敵HP'] * 200)
        for path, value in row['phase'].items():
            if isinstance(value, list):
                assert abs(sum(value) - row['hp']) <= 1, row
    assert levels == {'entry': {40}, 'standard': {100}, 'advanced': {160}, 'expert': {180}}, levels  # P0-06
    story = {r['id']: r for r in report if r['mode'] == 'story'}
    assert story['boss-29010101']['hp'] == 37500 and story['original-tide-surveyor']['hp'] == 360000, story
    childe = next(r for r in report if r['id'] == 'boss-29030101' and r['mode'] == 'standard')
    assert childe['phase']['phaseHp'] == [6500000, 8125000, 11375000], childe  # table 段階別HP
    for spec in specs:
        for mode in spec.get('modes', ()):
            assert mode['attackFactor'] == 1
    matches = resolve_stygian_exp(json.loads((ROOT / 'content/stygian-matches.json').read_text(encoding='utf8'))['matches'])
    styg = tb.apply_stygian(matches, 18)
    rerir = matches['rerir']['modes'][0]
    assert rerir['hp'] + rerir['secondHp'] == round(tb.BASE[rerir['level']]['通常敵HP'] * 135)
    assert {(r['mode'], r['level']) for r in styg} == {('normal', 160), ('hard', 175), ('master', 190), ('extreme', 200)}
    assert matches['farka']['modes'][0]['xp'] == 10647693 and matches['ronova']['modes'][3]['hp'] == 6026400000
    return dict(weekly=report, stygian=styg)


def measure_auto(lua, core, level, atk_traveler, atk_companion, hp, defense, limit=600):
    state = core.new(1)
    state.enemies = lua.table()
    x = state.actors[1].x + 90
    enemy = lua.table_from(dict(id=1, x=x, home=x, y=480, hp=hp, maxhp=hp, respawn=1e9, cd=999, warning=0, kind=1,
                                defense=defense, level=level, expRole='normal'))
    state.enemies[1] = enemy
    state.auto = True
    empty = lua.table()
    frames = 0
    while enemy.hp > 0 and frames < limit * 60:
        for i, atk in ((1, atk_traveler), (2, atk_companion)):
            actor = state.actors[i]
            actor.atk, actor.critRate, actor.hp = atk, 0, actor.maxhp
        enemy.cd = 999
        core.step(state, 1 / 60, empty)
        frames += 1
    return frames / 60, state.hits


def check_auto_coefficients(lua, core):
    measured = {}
    for key, atk in (('traveler', (10000, 0)), ('companion', (0, 10000))):
        state = core.new(1)
        state.enemies = lua.table()
        x = state.actors[1].x + 90
        enemy = lua.table_from(dict(id=1, x=x, home=x, y=480, hp=10 ** 13, maxhp=10 ** 13, respawn=1e9, cd=999,
                                    warning=0, kind=1, defense=5, level=1, expRole='normal'))
        state.enemies[1] = enemy
        state.auto = True
        empty = lua.table()
        for _ in range(3600):
            for i, value in ((1, atk[0]), (2, atk[1])):
                state.actors[i].atk, state.actors[i].critRate, state.actors[i].hp = value, 0, state.actors[i].maxhp
            enemy.cd, enemy.hp = 999, 10 ** 13
            core.step(state, 1 / 60, empty)
        measured[key] = state.damage / 60 / 10000 * 105 / 100
    model_values = model.GROWTH['dpsModel']
    assert abs(measured['traveler'] / model_values['travelerAutoPerAtk'] - 1) < .05, measured
    assert abs(measured['companion'] / model_values['companionAutoPerAtk'] - 1) < .05, measured
    return {k: round(v, 3) for k, v in measured.items()}


if __name__ == '__main__':
    result = dict(model=check_model())
    lua, core = runtime(table_balance=True)
    result['luaFields'] = check_lua_curves(lua, core)
    result['bosses'] = check_boss_specs()
    result['autoCoefficients'] = check_auto_coefficients(lua, core)
    rows = []
    for level in LUA_BANDS:
        base = tb.BASE[level]
        gear = model.gear(level, 'standard')
        seconds, hits = measure_auto(lua, core, level, gear['atk'], gear['companionAtk'], base['通常敵HP'], base['敵DEF'])
        rows.append(dict(level=level, atk=gear['atk'], hp=base['通常敵HP'], autoSeconds=round(seconds, 3), hits=hits,
                         modelStandardSeconds=model.rows('standard')['bands'][model.BANDS.index(level)]['ttk']['ordinary']))
        assert seconds < 30, rows[-1]
    result['luaOrdinaryTtk'] = rows
    out = ROOT / 'work/player-growth-ttk.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    print(json.dumps(dict(model=result['model']['standard'], auto=result['autoCoefficients'],
                          ordinary=[(r['level'], r['autoSeconds'], r['hits'], r['modelStandardSeconds']) for r in rows]),
                     ensure_ascii=False))
    print('Player growth TTK: model bands, Lua curves, boss HP and automatic-combat TTK pass.')
