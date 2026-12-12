"""Enemy master: every lab boss tied to one row of the enemy balance table (2026-11-20).

ChatGPT design audit 2026-12-12, P0-01/02/03/06 (docs/balance/ENEMY_MASTER_20261212.md):
  - P0-01 field bosses, local legends, weekly bosses and Stygian matches take level, HP and ATK
    multipliers, DEF and EXP from their table row (matched by table ID, not by a loose name).
  - P0-02 ordinary placements keep their own map level, but their class comes from the table:
    精鋭 HP x8 / ATK x1.5 / EXP x7, 大型精鋭 and 名前付き精鋭 x16 / x1.8 / x14, 章ボス x100 / x2.4.
    Story fights against weekly bosses are chapter bosses (x100 / x2.4) at the story level; the two
    original weekly bosses are weekly bosses (x200) at their table level.
  - P0-03 Mora: ordinary enemies round(10 x L^1.3); elite x7, large and named elite x14,
    field boss x45, local legend x32, chapter boss x70.
  - P0-06 weekly difficulties are Lv40/100/160/180 and Stygian Lv160/175/190/200 for every boss.
    Repeat EXP and first-clear EXP are the table's; repeat Mora uses the table's reward cycle
    (fight + 60 s wait) instead of the old 3-minute cycle.
"""
import json
from pathlib import Path

from experience import BOSS_REWARD_DRAFT, LEVELS, STYGIAN_MODE_IDS, WEEKLY_MODE_IDS

ROOT = Path(__file__).resolve().parent
TABLE = json.loads((ROOT / 'content/balance/enemy-balance-20261120.json').read_text(encoding='utf8'))
VARIANTS = TABLE['enemy_variants']
BASE = {row['Lv']: row for row in TABLE['level_baselines']}

WEEKLY_TABLE_MODE = {'entry': '入門', 'standard': '標準', 'advanced': '上級', 'expert': '最上級'}
STYGIAN_TABLE_MODE = {'normal': '通常', 'hard': 'ハード', 'master': 'マスター', 'extreme': '極限'}
# Forced time limits only where a match already has one: target time + room for phases and dodging.
STYGIAN_LIMIT = {'normal': 300, 'hard': 360, 'master': 450, 'extreme': 540}

# Lab IDs whose name differs from the table name.
ALIASES = {
    'icewind-coppelia': 'FON-054',
    'icewind-coppelius': 'FON-053',
    'boss-22120101': 'NAT-063',
    'legend-liyue_rulers_of_chizhang_mountains': 'LL-liyue_rulers_of_chizhang_mountains',
    'boss-29010101': 'MON-046',
    'boss-29020101': 'MON-047',
    'boss-29050101': 'INA-061',
    'boss-29070101': 'SUM-067',
    'boss-29091001': 'FON-060',
    'boss-29130201': 'NOD-054',
    'boss-29150101': 'SNE-059',
    'original-tide-surveyor': 'WEB:weekly:original-tide-surveyor',
    'original-twin-shuttle-loom': 'WEB:weekly:original-twin-shuttle-loom',
}

# Table class -> (role used by the lab, HP multiplier, ATK multiplier, Mora multiplier, EXP role).
ORDINARY_CLASS = {
    '精鋭': ('elite', 8, 1.5, 7),
    '大型精鋭': ('large', 16, 1.8, 14),
    '名前付き精鋭': ('large', 16, 1.8, 14),
    '章ボス': ('chapter', 100, 2.4, 70),
}
EXP_ROLE = {'elite': 'elite', 'large': 'large_elite', 'chapter': 'chapter_boss'}
BOSS_MORA = {'フィールドボス': 45, '高難度地域のボス': 45, '隠し世界のボス': 45, '地方伝説': 32}
CHAPTER = (100, 2.4, 70)
WEEKLY_HP = 200


def mora_at(level):
    """Ordinary enemy Mora: round(10 x L^1.3)."""
    level = max(1, min(200, int(level)))
    return int(10 * level ** 1.3 + .5)


MORA = [mora_at(level) for level in range(1, 201)]


def kills_per_minute(level):
    """Farm pace of the boss reward design (experience.farm_reward_exp)."""
    return 50 if level < 100 else 55 if level < 140 else 60


def _norm(name):
    for ch in '・ 　「」（）()：:':
        name = name.replace(ch, '')
    return name


_BY_ID = {}
for _row in VARIANTS:
    _BY_ID.setdefault(_row['敵ID'], []).append(_row)
_BY_NAME = {}
for _row in VARIANTS:
    _BY_NAME.setdefault(_norm(_row['敵名']), []).append(_row)


def table_rows(lab_id, name):
    """All difficulty rows of the table enemy a lab boss stands for."""
    if lab_id in ALIASES:
        return _BY_ID[ALIASES[lab_id]]
    rows = _BY_NAME.get(_norm(name))
    if not rows:
        raise KeyError(f'No table row for {lab_id} {name}')
    ids = {row['敵ID'] for row in rows}
    if len(ids) != 1:
        raise KeyError(f'Ambiguous table rows for {lab_id} {name}: {sorted(ids)}')
    return rows


def _row(rows, difficulty='標準'):
    for row in rows:
        if row['難易度'] == difficulty:
            return row
    raise KeyError(difficulty)


def repeat_mora(level, cycle_seconds):
    return int(MORA[level - 1] * kills_per_minute(level) * cycle_seconds / 60 + .5)


def first_mora(level, tier):
    return int(MORA[level - 1] * kills_per_minute(level) * tier['first_bonus_mora_minutes'] + .5)


def field_entry(spec):
    row = _row(table_rows(spec['id'], spec['name']))
    level = row['Lv']
    return dict(tableId=row['敵ID'], cls=row['分類'], level=level, hpMult=row['HP倍率'], atkMult=row['ATK倍率'],
                hp=int(round(BASE[level]['通常敵HP'] * row['HP倍率'])), xp=row['獲得EXP 通常'],
                mora=MORA[level - 1] * BOSS_MORA[row['分類']], labLevel=spec['level'])


def weekly_entry(spec):
    rows = table_rows(spec['id'], spec['name'])
    if spec.get('original'):
        row = _row(rows)
        level = row['Lv']
        return dict(tableId=row['敵ID'], original=True, level=level, hp=int(round(BASE[level]['通常敵HP'] * WEEKLY_HP)),
                    atkMult=row['ATK倍率'], xp=row['獲得EXP 通常'], mora=repeat_mora(level, row['報酬周回 秒']),
                    labLevel=spec['level'])
    tiers = dict(zip(WEEKLY_MODE_IDS, BOSS_REWARD_DRAFT['weekly_difficulties'], strict=True))
    modes = {}
    for mode_id in WEEKLY_MODE_IDS:
        row = _row(rows, WEEKLY_TABLE_MODE[mode_id])
        level = row['Lv']
        modes[mode_id] = dict(level=level, hp=int(round(BASE[level]['通常敵HP'] * row['HP倍率'])), atkMult=row['ATK倍率'],
                              xp=row['獲得EXP 通常'], firstXp=row['初回追加EXP'],
                              mora=repeat_mora(level, row['報酬周回 秒']), firstMora=first_mora(level, tiers[mode_id]))
    level = spec['level']
    return dict(tableId=rows[0]['敵ID'], level=level, modes=modes,
                story=dict(level=level, hp=int(round(BASE[level]['通常敵HP'] * CHAPTER[0])), atkMult=CHAPTER[1]))


def stygian_entry(key, match):
    rows = table_rows(key, match['name'])
    tiers = dict(zip(STYGIAN_MODE_IDS, BOSS_REWARD_DRAFT['stygian_difficulties'], strict=True))
    modes = {}
    for mode in match['modes']:
        row = _row(rows, STYGIAN_TABLE_MODE[mode['id']])
        level = row['Lv']
        entry = dict(level=level, hp=int(round(BASE[level]['通常敵HP'] * row['HP倍率'])), atkMult=row['ATK倍率'],
                     xp=row['獲得EXP 通常'], firstXp=row['初回追加EXP'],
                     mora=repeat_mora(level, row['報酬周回 秒']), firstMora=first_mora(level, tiers[mode['id']]),
                     itemLevel=min(220, level + 20), labLevel=mode['level'])
        if mode.get('limit') is not None:
            entry['limit'] = STYGIAN_LIMIT[mode['id']]
        modes[mode['id']] = entry
    return dict(tableId=rows[0]['敵ID'], modes=modes)


def ordinary_classes(placements):
    """Lab placement names whose table class is not 通常敵 -> lab class."""
    classes = {}
    for row in VARIANTS:
        if row['分類'] in ORDINARY_CLASS:
            classes.setdefault(row['敵名'], set()).add(ORDINARY_CLASS[row['分類']][0])
    out = {}
    for nodes in placements.values():
        for placement in nodes:
            name = placement.get('name')
            found = classes.get(name)
            if found:
                if len(found) != 1:
                    raise ValueError(f'Placement {name} has several table classes {found}')
                out[name] = next(iter(found))
    return dict(sorted(out.items()))


CLASS_SETTINGS = {cls: [hp, atk, mora, EXP_ROLE[cls]] for _, (cls, hp, atk, mora) in ORDINARY_CLASS.items()}


def build_master():
    field = json.loads((ROOT / 'content/field-boss-spawns.json').read_text(encoding='utf-8-sig'))['fieldBosses']
    weekly = json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses']
    matches = json.loads((ROOT / 'content/stygian-matches.json').read_text(encoding='utf8'))['matches']
    placements = json.loads((ROOT / 'content/enemy-spawns.json').read_text(encoding='utf-8-sig'))['nodes']
    return dict(
        field={spec['id']: field_entry(spec) for spec in field},
        weekly={spec['id']: weekly_entry(spec) for spec in weekly},
        stygian={key: stygian_entry(key, match) for key, match in matches.items()},
        ordinary=ordinary_classes(placements),
        classes=CLASS_SETTINGS,
        mora=MORA,
    )


if __name__ == '__main__':
    master = build_master()
    print(json.dumps({k: len(v) for k, v in master.items()}))
