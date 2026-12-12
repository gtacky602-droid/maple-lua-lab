"""Player growth vs. enemy balance table: ATK, party DPS and time-to-kill per level band.

Source of truth: content/balance/player-growth-20261212.json (player side) and
content/balance/enemy-balance-20261120.json (enemy side). Pure Python, no assets needed.

  python tools/player_growth_model.py             # print the TTK tables (markdown)
  python tools/player_growth_model.py --json OUT  # write all rows as JSON
  python tools/player_growth_model.py --fit       # suggest weapon base ATK that meets the v0.3 targets
"""
from argparse import ArgumentParser
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROWTH = json.loads((ROOT / 'content/balance/player-growth-20261212.json').read_text(encoding='utf8'))
TABLE = json.loads((ROOT / 'content/balance/enemy-balance-20261120.json').read_text(encoding='utf8'))
IMPRINT = json.loads((ROOT / 'content/imprint-settings.json').read_text(encoding='utf8'))
SKILLS = json.loads((ROOT / 'content/skill-catalog.json').read_text(encoding='utf8'))['skills']
BASE = {row['Lv']: row for row in TABLE['level_baselines']}
COMPANION_WEAPONS = json.loads((ROOT / 'content/balance/companion-weapons-20261212.json').read_text(encoding='utf8'))['items']
# P0-04: the companion's tiered weapon (+6 in the standard case, as the v0.4 Lv160 comparison gear).
COMPANION_UPGRADE = {'minimal': 0, 'standard': 6, 'max': 10}

BANDS = (1, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200)
CATEGORIES = (('ordinary', '通常敵', 1, 1.3333), ('elite', '精鋭', 8, 10.6667),
              ('bigElite', '大型精鋭', 16, 21.3333), ('legend', '地方伝説', 32, 42.6667),
              ('fieldBoss', 'フィールドボス', 45, 60.0))
WEEKLY = (('入門', 40), ('標準', 100), ('上級', 160), ('最上級', 180))
WEEKLY_HP, WEEKLY_TTK = 200, 266.6667
STYGIAN = (('通常', 160, 135, 225, 180, 300), ('ハード', 175, 180, 270, 240, 360),
           ('マスター', 190, 225, 337.5, 300, 450), ('極限', 200, 270, 405, 360, 540))


def anchor(points, level):
    for (a, va), (b, vb) in zip(points, points[1:]):
        if level <= b:
            t = (level - a) / (b - a)
            return vb * t if va == 0 else va * (vb / va) ** t
    return points[-1][1]


def upgrade_factor(n):
    w = GROWTH['weaponUpgrade']
    return 1 + w['linear'] * n + w['quadratic'] * n * n


def weapon_value(atk, n):
    # Same rounding as weapons.lua attackValue (basis points).
    return math.floor(atk * (10000 + 1200 * n + 135 * n * n) / 10000 + .5)


def weapon_cost(weapon, n):
    return weapon['upgradeMora'] * n * (n + 1) // 2


ART = GROWTH['artifacts']


def artifact_stat(slot, item_lv, rarity, enhance, stars=0):
    cap = ART['enhanceCap'][str(rarity)]
    factor = ART['rarityFactor'][str(rarity)] * (.2 + .8 * enhance / cap)
    if slot <= 2:
        base = anchor(ART['flowerAnchors'] if slot == 1 else ART['featherAnchors'], item_lv)
        return math.floor(base * factor * IMPRINT['fixedMainStatMultipliers'][stars] + .5)
    base = (ART['percentMain']['sands'], ART['percentMain']['goblet'], ART['percentMain']['circlet'])[slot - 3]
    return math.floor(base * factor * IMPRINT['percentMainStatMultipliers'][stars] * 100 + .5) / 100


def artifact_cost(rarity, enhance):
    return sum(e * 200 * rarity ** 2 for e in range(4, enhance + 1, 4))


def mora_at(level):
    return anchor(GROWTH['earnedMora']['points'], level) if level > 1 else 0


def best_weapon(level):
    owned = [(w['acquireLevel'], key) for key, w in GROWTH['weapons'].items() if w['acquireLevel'] <= level]
    return max(owned)[1]


def rarity_odds(enemy_level):
    odds = ART['rarityOdds'][0][1]
    for start, row in ART['rarityOdds']:
        if enemy_level >= start:
            odds = row
    return odds


def standard_rarity(level):
    lo, hi = max(1, level - 20), level
    kills = 0.0
    for start, end, count in GROWTH['huntKillsPerBand']['bands']:
        overlap = max(0, min(hi, end) - max(lo, start))
        kills += count * overlap / (end - start)
    per_slot = kills * ART['ordinaryDropRate'] / 5
    odds = rarity_odds(lo)
    for rarity in (5, 4, 3):
        expected = per_slot * sum(odds[str(r)] for r in range(rarity, 6))
        if expected >= 1:
            return rarity, per_slot
    return None, per_slot


def atk_of(weapon_atk, n, feather, pct):
    return math.floor((weapon_value(weapon_atk, n) + feather) * (1 + pct / 100))


def companion_weapon(level, case):
    owned = [w for w in COMPANION_WEAPONS if w['unlockLevel'] <= level and w['type'] == '弓']
    if not owned:
        return 4  # starter weapon
    return weapon_value(max(owned, key=lambda w: w['unlockLevel'])['atk'], COMPANION_UPGRADE[case])


def owned_weapons(level):
    return [key for key, w in GROWTH['weapons'].items() if w['acquireLevel'] <= level]


def gear(level, case):
    """Return the traveler and companion loadout for one case at one level.

    Since the 2026-12-12 extra swords the standard and max cases take the strongest owned sword
    for the budget (a new sword +0 can be weaker than the previous one +10; the player keeps the
    stronger one), not simply the newest. Minimal stays on the newest sword +0."""
    if case != 'minimal':
        rows = [gear_with(level, case, key) for key in owned_weapons(level)]
        return max(rows, key=lambda row: (row['atk'], GROWTH['weapons'][row['weapon']]['acquireLevel']))
    return gear_with(level, case, best_weapon(level))


def gear_with(level, case, weapon_id):
    weapon = GROWTH['weapons'][weapon_id]
    if case == 'minimal':
        return dict(weapon=weapon_id, upgrade=0, rarity=None, itemLv=None, enhance=0, stars=0,
                    atk=weapon_value(weapon['atk'], 0), companionAtk=companion_weapon(level, case), cost=0, budget=0)
    if case == 'max':
        item_lv, rarity, enhance, stars, n = min(220, level + 26), 5, 20, IMPRINT['caps']['5'], 10
        budget = None
    else:
        item_lv = max(21, level)
        rarity, _ = standard_rarity(level)
        stars = 0
        if rarity is None:
            budget = mora_at(level) * GROWTH['standardProgression']['moraBudget']
            n = max(k for k in range(11) if weapon_cost(weapon, k) <= budget)
            return dict(weapon=weapon_id, upgrade=n, rarity=None, itemLv=None, enhance=0, stars=0,
                        atk=weapon_value(weapon['atk'], n), companionAtk=companion_weapon(level, case), cost=weapon_cost(weapon, n),
                        budget=round(budget))
        budget = mora_at(level) * GROWTH['standardProgression']['moraBudget']
    pct_fixed = 4 * ART['substatAtkPct'] + ART['setAtkPct']

    def evaluate(n, enhance):
        feather = artifact_stat(2, item_lv, rarity, enhance, stars)
        pct = pct_fixed + artifact_stat(3, item_lv, rarity, enhance, stars)
        return atk_of(weapon['atk'], n, feather, pct)

    if case == 'standard':
        best = None
        cap = ART['enhanceCap'][str(rarity)]
        for n in range(0, 11):
            for enhance in range(0, cap + 1, 4):
                cost = weapon_cost(weapon, n) + 5 * artifact_cost(rarity, enhance)
                if cost > budget:
                    continue
                value = evaluate(n, enhance)
                if best is None or value > best[0] or (value == best[0] and cost < best[3]):
                    best = (value, n, enhance, cost)
        atk, n, enhance, cost = best
    else:
        atk, cost = evaluate(n, enhance), None
    companion_feather = artifact_stat(2, item_lv, rarity, 0 if case == 'standard' else enhance, stars)
    companion_pct = pct_fixed + artifact_stat(3, item_lv, rarity, 0 if case == 'standard' else enhance, stars)
    companion = math.floor((companion_weapon(level, case) + companion_feather) * (1 + companion_pct / 100))
    return dict(weapon=weapon_id, upgrade=n, rarity=rarity, itemLv=item_lv, enhance=enhance, stars=stars,
                atk=atk, companionAtk=companion, cost=cost, budget=None if budget is None else round(budget))


def skill_potential(level):
    values = []
    for skill in SKILLS:
        if skill['owner'] != 'traveler' or not skill.get('damage_segments') or (skill.get('unlock_level') or 999) > level:
            continue
        damage = sum(seg.get('pct_per_hit', 0) * seg.get('hit_count', 1) for seg in skill['damage_segments']) / 100
        values.append(damage / max(skill.get('cooldown_seconds') or 1, 1))
    return sum(sorted(values, reverse=True)[:4])


def traveler_k(level, case):
    model = GROWTH['dpsModel']
    if case == 'minimal':
        return model['travelerAutoPerAtk']
    if case == 'max':
        return model['travelerFullKitPerAtk']
    share = skill_potential(level) / skill_potential(model['fullKitLevel'])
    return model['travelerAutoPerAtk'] + (model['travelerFullKitPerAtk'] - model['travelerAutoPerAtk']) * min(1, share)


def party_dps(level, case, defense):
    g = gear(level, case)
    raw = traveler_k(level, case) * g['atk'] + GROWTH['dpsModel']['companionAutoPerAtk'] * g['companionAtk']
    return raw * 100 / (100 + defense), g


def rows(case):
    out = []
    for level in BANDS:
        base = BASE[level]
        dps, g = party_dps(level, case, base['敵DEF'])
        row = dict(level=level, case=case, gear=g, partyDps=round(dps), targetDps=base['目標パーティDPS'],
                   dpsRatio=round(dps / base['目標パーティDPS'], 3), ttk={})
        for key, _, hp_mult, target in CATEGORIES:
            row['ttk'][key] = round(base['通常敵HP'] * hp_mult / dps, 2)
        out.append(row)
    weekly = []
    for mode, level in WEEKLY:
        base = BASE[level]
        dps, g = party_dps(level, case, base['敵DEF'])
        weekly.append(dict(mode=mode, level=level, hp=base['通常敵HP'] * WEEKLY_HP,
                           seconds=round(base['通常敵HP'] * WEEKLY_HP / dps, 1), target=WEEKLY_TTK, atk=g['atk']))
    stygian = []
    for mode, level, hp_mult, ronova_mult, target, ronova_target in STYGIAN:
        base = BASE[level]
        dps, g = party_dps(level, case, base['敵DEF'])
        stygian.append(dict(mode=mode, level=level, seconds=round(base['通常敵HP'] * hp_mult / dps, 1), target=target,
                            ronovaSeconds=round(base['通常敵HP'] * ronova_mult / dps, 1), ronovaTarget=ronova_target,
                            atk=g['atk']))
    return dict(bands=out, weekly=weekly, stygian=stygian)


def target_atk(level):
    return anchor(GROWTH['atkTargets'], level)


def fit(to_table=False):
    ids = sorted(GROWTH['weapons'], key=lambda k: GROWTH['weapons'][k]['acquireLevel'])
    for index, key in enumerate(ids):
        start = GROWTH['weapons'][key]['acquireLevel']
        end = GROWTH['weapons'][ids[index + 1]]['acquireLevel'] if index + 1 < len(ids) else 201
        levels = [lv for lv in range(start, end) if lv in BANDS or lv == start]
        original = GROWTH['weapons'][key]['atk']
        best = None
        for exponent in range(0, 600):
            raw = 10 ** (exponent / 100)
            candidate = int(float(f'{raw:.2g}'))
            GROWTH['weapons'][key]['atk'] = max(1, candidate)
            if to_table:
                error = sum(math.log(party_dps(lv, 'standard', BASE[lv]['敵DEF'])[0] / BASE[lv]['目標パーティDPS']) ** 2
                            for lv in levels if lv >= 30)
            else:
                error = sum(math.log(gear(lv, 'standard')['atk'] / target_atk(lv)) ** 2 for lv in levels)
            if best is None or error < best[0]:
                best = (error, GROWTH['weapons'][key]['atk'])
        GROWTH['weapons'][key]['atk'] = original
        print(key, 'levels', levels, 'suggested atk', best[1], 'current', original)


def fmt(seconds):
    return f'{seconds:,.1f}' if seconds >= 10 else f'{seconds:.2f}'


def markdown(cases):
    lines = []
    for case in cases:
        data = rows(case)
        lines.append(f'### {case}')
        lines.append('')
        lines.append('| Lv | 武器 | 聖遺物 | 旅人ATK | 仲間ATK | パーティDPS | 表の目標DPS | 比 | 通常 | 精鋭 | 大型精鋭 | 地方伝説 | フィールドボス |')
        lines.append('| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
        for row in data['bands']:
            g = row['gear']
            art = '-' if g['rarity'] is None else f"★{g['rarity']} Lv{g['itemLv']} +{g['enhance']}" + (f" 刻印{g['stars']}" if g['stars'] else '')
            t = row['ttk']
            lines.append(f"| {row['level']} | {g['weapon']} +{g['upgrade']} | {art} | {g['atk']:,} | {g['companionAtk']:,} | "
                         f"{row['partyDps']:,} | {row['targetDps']:,.0f} | {row['dpsRatio']:.2f} | {fmt(t['ordinary'])} | "
                         f"{fmt(t['elite'])} | {fmt(t['bigElite'])} | {fmt(t['legend'])} | {fmt(t['fieldBoss'])} |")
        lines.append('')
        lines.append('週ボス（表の目標 267秒）: ' + ' / '.join(f"{w['mode']} Lv{w['level']} {fmt(w['seconds'])}秒" for w in data['weekly']))
        lines.append('')
        lines.append('幽境: ' + ' / '.join(f"{s['mode']} Lv{s['level']} {fmt(s['seconds'])}秒(目標{s['target']}) ロノヴァ{fmt(s['ronovaSeconds'])}秒(目標{s['ronovaTarget']})" for s in data['stygian']))
        lines.append('')
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--json', type=Path)
    parser.add_argument('--fit', action='store_true')
    parser.add_argument('--fit-table', action='store_true')
    args = parser.parse_args()
    if args.fit or args.fit_table:
        fit(args.fit_table)
    elif args.json:
        args.json.write_text(json.dumps({case: rows(case) for case in ('standard', 'minimal', 'max')},
                                        ensure_ascii=False, indent=1) + '\n', encoding='utf8')
    else:
        print(markdown(('standard', 'minimal', 'max')))
