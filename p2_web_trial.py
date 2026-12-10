"""Opt-in calibration on five real encounters. Each VM owns its combat data."""
import json


def read_proposals(root):
    return json.loads((root / 'evidence/p2-web-five/proposals.json').read_bytes())


def apply_weekly(specs, row):
    spec = next(s for s in specs if s['id'] == row['id'])
    assert spec['hp'] == row['current']['hp']
    spec['hp'] = row['P2']['hp']


def apply_stygian(specs, row):
    match, rank = row['id'].split(':')
    mode = next(m for m in specs[match]['modes'] if m['id'] == rank)
    assert mode['hp'] == row['current']['hp']
    mode.update(hp=row['P2']['hp'], limit=row['P2']['limit_seconds'])


def apply_placements(nodes, data):
    for node, row in data['ordinary'].items():
        standard, trial = row['current'], row['P2']
        group = [e for e in nodes[node] if e.get('hp', 15) == standard['hp']
                 and e.get('contactDamage', 14) == standard['contactDamage']
                 and e.get('respawnSeconds', 6) == 6 and 'x' in e
                 and 'questPhase' not in e and not e.get('dailyElite')]
        assert group
        for enemy in group:
            enemy.update(hp=trial['hp'], contactDamage=trial['contactDamage'])
    row = data['chapter']
    chief, = [e for group in nodes.values() for e in group if e['id'] == row['id']]
    assert chief['hp'] == row['current']['hp']
    chief.update(hp=row['P2']['hp'], contactDamage=row['P2']['contactDamage'])


def install_combat_hooks(root, lua, core, data):
    weekly, stygian = data['weekly'], data['stygian']
    install = lua.execute((root / 'p2-web-combat.lua').read_text(encoding='utf8'))
    install(core, weekly['id'], weekly['current']['hp'], lua.table_from(weekly['P2']),
            *stygian['id'].split(':'), lua.table_from(stygian['P2']))
