"""Settings for the native enemy master (native/r562-enemy-master.mjs), ChatGPT audit P0-01/02/03/06.

Everything the native Lua needs is precomputed here from the lab content with table_balance.py and
enemy_master.py, so the native side only copies numbers onto its specs:
  field[id]    = [level, hp, atkScale, mora, xp]
  weekly[id]   = {modes: {mode: [level, hp, atkScale, xp, firstXp, mora, firstMora]}, story: [hp, atkScale]}
                 (original weekly bosses: story only, plus [mora, xp] for the kill)
  stygian[key] = {mode: [level, hp, atkScale, xp, firstXp, mora, firstMora, itemLevel, limit or 0]}
  ordinary     = placement name -> class, classes = class -> [hp mult, atk mult, mora mult, exp role]
  mora         = round(10 x L^1.3) for Lv1-200
  python tools/build_native_enemy_master.py   # writes content/balance/native-enemy-master-20261212.json
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import enemy_master as em  # noqa: E402
import table_balance as tb  # noqa: E402
from experience import resolve_stygian_exp, resolve_weekly_rewards  # noqa: E402


def build():
    field = json.loads((ROOT / 'content/field-boss-spawns.json').read_text(encoding='utf-8-sig'))['fieldBosses']
    weekly = resolve_weekly_rewards(json.loads((ROOT / 'content/weekly-boss-spawns.json').read_text(encoding='utf8'))['weeklyBosses'])
    matches = resolve_stygian_exp(json.loads((ROOT / 'content/stygian-matches.json').read_text(encoding='utf8'))['matches'])
    labs = {spec['id']: copy.deepcopy(spec) for spec in weekly}
    reference = tb._reference_hit(field)
    tb.apply_field(field)
    tb.apply_weekly(weekly, reference)
    tb.apply_stygian(matches, reference)
    scale = lambda v: round(v, 4)
    out = dict(version='2026-12-12-enemy-master', field={}, weekly={}, stygian={},
               ordinary=tb.config()['ordinary'], classes=em.CLASS_SETTINGS, mora=em.MORA,
               expect=dict(field={}, weekly={}, stygian={}))
    for spec in field:
        out['field'][spec['id']] = [spec['level'], spec['hp'], scale(spec['tableAtkScale']), spec['mora'], spec['tableXp']]
        out['expect']['field'][spec['id']] = spec['hp']
    for spec in weekly:
        entry = dict(story=[spec['storyHp'], scale(spec['storyAtkScale'])])
        out['expect']['weekly'][spec['id'] + ':story'] = spec['storyHp']
        if spec.get('original'):
            entry['kill'] = [spec['mora'], spec['tableXp']]
            assert spec['level'] == labs[spec['id']]['level'], spec['id']  # table Lv30/34 = lab level
        else:
            entry['modes'] = {}
            for mode in spec['modes']:
                entry['modes'][mode['id']] = [mode['level'], mode['draftHp'], scale(mode['tableAtkScale']),
                                              mode['xp'], mode['firstXp'], mode['mora'], mode['firstMora']]
                out['expect']['weekly'][f"{spec['id']}:{mode['id']}"] = mode['draftHp']
        out['weekly'][spec['id']] = entry
    for key, match in matches.items():
        out['stygian'][key] = {}
        for mode in match['modes']:
            total = mode['hp'] + (mode.get('secondHp') or 0)
            out['stygian'][key][mode['id']] = [mode['level'], total, scale(mode['tableAtkScale']), mode['xp'], mode['firstXp'],
                                               mode['mora'], mode['firstMora'], mode['itemLevel'], mode.get('limit') or 0]
            out['expect']['stygian'][f"{key}:{mode['id']}"] = total
    return out


if __name__ == '__main__':
    path = ROOT / 'content/balance/native-enemy-master-20261212.json'
    path.write_text(json.dumps(build(), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf8')
    print(path, path.stat().st_size)
