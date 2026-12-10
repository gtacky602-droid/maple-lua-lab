"""Check the enemies shown for a quest area on the selected map."""

from runtime import native


def check_composition(core, state, selected, node, expected):
    assert selected.fieldEnemyCount == len(core.enemySpawns[node]) == 4
    assert selected.entryEnemyCount == sum(expected.values())
    assert native(selected.entrySpecies) == expected


def check_entry(core, state, node, expected):
    core.action(state, 'world_map_focus:' + node)
    selected = core.frame(state).worldMap.selected
    assert selected.id == node
    check_composition(core, state, selected, node, expected)
    core.action(state, 'world_map_close')
