"""Write the compact settings the native diff (native/r557-enemy-balance.mjs) embeds.

The native Lua computes HP from its own spec levels with the same formulas as table_balance.py;
this file carries only what needs the lab content: level baselines, weapon ATK, and the boss
attack coefficients (table mean hit / the lab boss's own mean hit).
  python tools/build_native_table_balance.py   # writes content/balance/native-table-balance-20261212.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import table_balance as tb  # noqa: E402
from experience import resolve_stygian_exp, resolve_weekly_rewards  # noqa: E402


def build():
    field = json.loads((ROOT / 'content/field-boss-spawns.json').read_text(encoding='utf-8-sig'))['fieldBosses']
    weekly = resolve_weekly_rewards(json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'])
    matches = resolve_stygian_exp(json.loads((ROOT / 'content/stygian-matches.json').read_text(encoding='utf8'))['matches'])
    reference = tb._reference_hit(field)
    field_report = tb.apply_field(field)
    weekly_report = tb.apply_weekly(weekly, reference)
    stygian_report = tb.apply_stygian(matches, reference)
    scale = lambda v: round(v, 4)
    out = {
        'version': '2026-12-12-optionB',
        'base': [[tb.BASE[lv]['通常敵HP'], tb.BASE[lv]['通常敵ATK'], tb.BASE[lv]['敵DEF']] for lv in range(1, 201)],
        'weapons': {k: v['atk'] for k, v in tb.GROWTH['weapons'].items()},
        'elite': list(tb.CATEGORY['elite']),
        'contactMult': tb.ORDINARY_CONTACT_MULT,
        'playerDef': tb.PLAYER_DEF,
        'reference': scale(reference),
        'fieldHp': {'fieldBoss': tb.CATEGORY['fieldBoss'][0], 'legend': tb.CATEGORY['legend'][0]},
        'weeklyHp': tb.WEEKLY_HP,
        'stygianHp': tb.STYGIAN_HP,
        'ronovaHp': tb.RONOVA_HP,
        'phase': {k: list(v) for k, v in tb.WEEKLY_PHASE_FIELDS.items()},
        'proportional': {k: [v[0], list(v[1])] for k, v in tb.FIELD_PROPORTIONAL.items()},
        'field': {row['id']: scale(row['atkScale']) for row in field_report},
        'weekly': {},
        'stygian': {},
        'expect': {
            'field': {row['id']: row['hp'] for row in field_report},
            'weekly': {f"{row['id']}:{row['mode']}": row['hp'] for row in weekly_report},
            'stygian': {f"{row['match']}:{row['mode']}": row['hp'] for row in stygian_report},
        },
    }
    for row in weekly_report:
        out['weekly'].setdefault(row['id'], {})[row['mode']] = scale(row['atkScale'])
    for row in stygian_report:
        out['stygian'].setdefault(row['match'], {})[row['mode']] = scale(row['atkScale'])
    return out


if __name__ == '__main__':
    path = ROOT / 'content/balance/native-table-balance-20261212.json'
    path.write_text(json.dumps(build(), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
    print(path, path.stat().st_size)
