"""Apply the enemy balance table (2026-11-20) and the option-B player curves to lab specs.

Enemy HP/ATK/DEF depend only on level and category in the table:
  HP = 通常敵HP[Lv] x HP multiplier, ATK = 通常敵ATK[Lv] x ATK multiplier, DEF = 敵DEF[Lv].
The lab keeps each spawn's own level (placement level, boss spec level, mode level).
Boss attacks get one coefficient per boss x difficulty: the table's mean single-hit damage at that
level divided by the lab's own mean hit for that boss (or the lab-wide median when a boss has no
damage values in its JSON spec). Hitboxes, timings and attack patterns are not touched.
"""
import json
from pathlib import Path
from statistics import mean, median

import enemy_master as em

ROOT = Path(__file__).resolve().parent
TABLE = json.loads((ROOT / 'content/balance/enemy-balance-20261120.json').read_text(encoding='utf8'))
GROWTH = json.loads((ROOT / 'content/balance/player-growth-20261212.json').read_text(encoding='utf8'))
BASE = {row['Lv']: row for row in TABLE['level_baselines']}
PLAYER_DEF = 50

# (HP multiplier, ATK multiplier) per table category.
CATEGORY = {
    'ordinary': (1, 1.0), 'elite': (8, 1.5), 'bigElite': (16, 1.8), 'legend': (32, 2.4),
    'fieldBoss': (45, 2.0), 'chapter': (100, 2.4),
}
WEEKLY_HP = 200
WEEKLY_ATK = {'entry': 2.38, 'standard': 2.8, 'advanced': 3.08, 'expert': 3.36}
WEEKLY_TABLE_MODE = {'entry': '入門', 'standard': '標準', 'advanced': '上級', 'expert': '最上級'}
STYGIAN_HP = {'normal': 135, 'hard': 180, 'master': 225, 'extreme': 270}
RONOVA_HP = {'normal': 225, 'hard': 270, 'master': 337.5, 'extreme': 405}
STYGIAN_ATK = {'normal': 2.8, 'hard': 3.024, 'master': 3.248, 'extreme': 3.472}
STYGIAN_TABLE_MODE = {'normal': '通常', 'hard': 'ハード', 'master': 'マスター', 'extreme': '極限'}
ORDINARY_CONTACT_MULT = 0.9  # table 体当たり (D-slime_small-1 etc.)

# P0-04/05 (ChatGPT audit 2026-12-12 §5.2): max HP = floor((120 + flower HP) x (1 + HP%) x Hc), base DEF per
# character (damage taken x 150 / (100 + DEF): the table's hits assume DEF 50), shields <= 35% of max HP.
DEFENSE = json.loads((ROOT / 'content/balance/player-defense-20261212.json').read_text(encoding='utf8'))
PLAYER_BASE_HP = DEFENSE['baseHp']
CHARACTERS = {k: tuple(v) for k, v in DEFENSE['characters'].items()}
SHIELD_CAP = DEFENSE['shieldCap']
assert DEFENSE['tableDef'] == PLAYER_DEF
COMPANION_WEAPONS = json.loads((ROOT / 'content/balance/companion-weapons-20261212.json').read_text(encoding='utf8'))

# Weekly per-phase HP fields. The table's 段階別HP keeps the lab's own phase shares, so the fields
# are scaled by total. Fields that are counts (loom shuttleHP, apep defense.wallHp, heretic WH13
# anchor_count_hp) are deliberately left out.
WEEKLY_PHASE_FIELDS = {
    'childe': ('phaseHp',), 'signora': ('cryoHp', 'pyroHp'), 'shouki': ('p1Hp', 'p2Hp'),
    'apep': ('darkHp', 'primeHp'), 'narwhal': ('shadowHp',), 'knave': ('secondHp',),
    'game_before_gate': ('pieceKingHp', 'pieceQueenHp', 'kingHp', 'queenHp'),
    'false_moon': ('rift.shadowHp',), 'heretic': ('p2Hp',),
}
FIELD_PROPORTIONAL = {
    'driftingSnow': ('coffin', ('heal',)),
    'immortalConstruct': ('life', ('cost', 'healOnHit', 'healBudget')),
    'knuckleDuck': ('ward', ('unitHp',)),
    'whispererNightmares': ('ward', ('max', 'unitHp')),
}


def level(value):
    return max(1, min(200, int(value or 1)))


def hp_at(lv, mult):
    return int(round(BASE[level(lv)]['通常敵HP'] * mult))


def atk_at(lv, mult):
    return BASE[level(lv)]['通常敵ATK'] * mult


def hit_at(lv, atk_mult, skill_mult):
    return atk_at(lv, atk_mult) * skill_mult * 100 / (100 + PLAYER_DEF)


def _table_skill_mean(names, mode=None):
    rows = [row for row in TABLE['attack_components']
            if row['敵名'] in names and (mode is None or row['難易度'] == mode) and row['判定種別'] == '攻撃']
    values = [row['技倍率'] for row in rows if row.get('技倍率')]
    return mean(values) if values else None


def _lab_hits(spec):
    hits = []
    moves = spec.get('moves') or ()
    for move in (moves.values() if isinstance(moves, dict) else moves):
        if isinstance(move, dict) and isinstance(move.get('damage'), (int, float)) and move['damage'] > 0:
            hits.append(move['damage'])
    damage = spec.get('damage')
    if isinstance(damage, dict):
        hits += [v for v in damage.values() if isinstance(v, (int, float)) and v > 1]
    return hits


def _get(spec, path):
    node = spec
    for key in path.split('.')[:-1]:
        node = node.get(key, {})
    return node, path.split('.')[-1]


def config():
    """Lua-side settings for table-balance.lua."""
    return {
        'base': [[BASE[lv]['通常敵HP'], BASE[lv]['通常敵ATK'], BASE[lv]['敵DEF']] for lv in range(1, 201)],
        'elite': list(CATEGORY['elite']),
        'contactMult': ORDINARY_CONTACT_MULT,
        'playerDef': PLAYER_DEF,
        'phase': {key: list(value) for key, value in WEEKLY_PHASE_FIELDS.items()},
        'ordinary': em.ordinary_classes(json.loads((ROOT / 'content/enemy-spawns.json').read_text(encoding='utf-8-sig'))['nodes']),
        'classes': em.CLASS_SETTINGS,
        'mora': em.MORA,
        'baseHp': PLAYER_BASE_HP,
        'characters': {k: list(v) for k, v in CHARACTERS.items()},
        'shieldCap': SHIELD_CAP,
    }


def apply_weapons(weapons):
    for weapon in weapons['items']:
        if weapon['id'] in GROWTH['weapons']:
            weapon['atk'] = GROWTH['weapons'][weapon['id']]['atk']
    # P0-04: tiered companion weapons shared by type (owned from their unlock level).
    weapons['items'].extend(dict(item) for item in COMPANION_WEAPONS['items'])


def _reference_hit(field_specs):
    hits = [hit for spec in field_specs for hit in _lab_hits(spec)]
    return median(hits) if hits else 18


def apply_field(field_specs):
    """Field bosses and local legends at their table row (enemy_master.field_entry)."""
    reference = _reference_hit(field_specs)
    report = []
    for spec in field_specs:
        entry = em.field_entry(spec)
        category = 'legend' if spec['id'].startswith('legend-') else 'fieldBoss'
        lv = entry['level']
        spec['labLevel'] = spec['level']
        spec['level'] = lv
        spec['baseHp'] = spec['hp']
        spec['hp'] = entry['hp']
        spec['mora'] = entry['mora']
        spec['tableXp'] = entry['xp']
        ratio = spec['hp'] / spec['baseHp']
        scaled = FIELD_PROPORTIONAL.get(spec.get('controller'))
        if scaled and scaled[0] in spec:
            key, fields = scaled
            for field in fields:
                if field in spec[key]:
                    spec[key][field] = round(spec[key][field] * ratio)
        skill = _table_skill_mean({spec['name']}) or 1.0
        lab = _lab_hits(spec)
        lab_mean = mean(lab) if lab else reference
        spec['tableAtkScale'] = hit_at(lv, entry['atkMult'], skill) / lab_mean
        spec['tableDefense'] = BASE[lv]['敵DEF']
        report.append(dict(id=spec['id'], category=category, level=lv, hp=spec['hp'], mora=spec['mora'], xp=spec['tableXp'],
                           atkScale=round(spec['tableAtkScale'], 3)))
    return report


def _phase(spec, fields, total):
    ratio = total / spec['hp']
    phase = {}
    for path in fields:
        node, key = _get(spec, path)
        value = node.get(key)
        if isinstance(value, list):
            parts = [int(round(v * ratio)) for v in value]
            parts[-1] += int(round(sum(value) * ratio)) - sum(parts)
            phase[path] = parts
        elif isinstance(value, (int, float)):
            phase[path] = int(round(value * ratio))
    return phase


def apply_weekly(weekly_specs, reference):
    """Weekly difficulties at Lv40/100/160/180 with the table's EXP; the story fight is a chapter boss."""
    report = []
    for spec in weekly_specs:
        entry = em.weekly_entry(spec)
        fields = WEEKLY_PHASE_FIELDS.get(spec.get('controller'), ())
        skills = _table_skill_mean({spec['name'], spec['name'].replace('・', '')})
        lab = _lab_hits(spec)
        lab_mean = mean(lab) if lab else reference
        if entry.get('original'):
            lv = entry['level']
            spec['storyHp'] = entry['hp']
            spec['storyPhase'] = _phase(spec, fields, entry['hp'])
            spec['mora'] = entry['mora']
            spec['tableXp'] = entry['xp']
            spec['storyAtkScale'] = hit_at(lv, entry['atkMult'], skills or 1.0) / lab_mean
            report.append(dict(id=spec['id'], mode='story', level=lv, hp=entry['hp'], atkScale=round(spec['storyAtkScale'], 3)))
            continue
        story = entry['story']
        spec['storyHp'] = story['hp']
        spec['storyPhase'] = _phase(spec, fields, story['hp'])
        spec['storyAtkScale'] = hit_at(story['level'], story['atkMult'], skills or 1.0) / lab_mean
        report.append(dict(id=spec['id'], mode='story', level=story['level'], hp=story['hp'],
                           atkScale=round(spec['storyAtkScale'], 3)))
        for mode in spec.get('modes', ()):
            table = entry['modes'][mode['id']]
            lv = table['level']
            mode['level'] = lv
            for key in ('xp', 'firstXp', 'mora', 'firstMora'):
                mode[key] = table[key]
            total = table['hp']
            mode['draftHp'] = total
            mode['tableHp'] = True
            mode['attackFactor'] = 1
            mode['tablePhase'] = _phase(spec, fields, total)
            skill = _table_skill_mean({spec['name']}, WEEKLY_TABLE_MODE.get(mode['id'])) or skills or 1.0
            mode['tableAtkScale'] = hit_at(lv, table['atkMult'], skill) / lab_mean
            mode['tableDefense'] = BASE[lv]['敵DEF']
            report.append(dict(id=spec['id'], mode=mode['id'], level=lv, hp=total, phase=mode['tablePhase'],
                               xp=mode['xp'], mora=mode['mora'], atkScale=round(mode['tableAtkScale'], 3)))
    return report


def apply_stygian(matches, reference):
    """Stygian at Lv160/175/190/200 for every match, rewards from the table's EXP and cycle."""
    report = []
    for key, match in matches.items():
        entry = em.stygian_entry(key, match)
        lab = _lab_hits(match)
        for mode in match['modes']:
            table = entry['modes'][mode['id']]
            lv = table['level']
            mode['labLevel'] = mode['level']
            mode['level'] = lv
            for field in ('xp', 'firstXp', 'mora', 'firstMora', 'itemLevel', 'limit'):
                if field in table:
                    mode[field] = table[field]
            total = table['hp']
            second = mode.get('secondHp')
            if isinstance(second, (int, float)) and second > 0:
                first = int(round(total * mode['hp'] / (mode['hp'] + second)))
                mode['secondHp'] = total - first
                mode['hp'] = first
            else:
                mode['hp'] = total
            mode['draftHp'] = True
            mode['tableHp'] = True
            skill = _table_skill_mean({match['name']}, STYGIAN_TABLE_MODE[mode['id']]) or 1.0
            # damageScale already scales the lab's per-mode damage; the coefficient replaces it.
            mode['tableAtkScale'] = hit_at(lv, table['atkMult'], skill) / (mean(lab) if lab else reference)
            mode['damageScale'] = 1 if mode.get('damageScale') is not None else mode.get('damageScale')
            if mode.get('attackScale') is not None:  # P0-05: no second multiplier on top of the table ATK
                mode['attackScale'] = 1
            mode['tableDefense'] = BASE[lv]['敵DEF']
            report.append(dict(match=key, mode=mode['id'], level=lv, hp=total, xp=mode['xp'], mora=mode['mora'],
                               atkScale=round(mode['tableAtkScale'], 3)))
    return report
