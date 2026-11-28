"""Verify the revised hunts through map guidance, real gates and daily settlement."""
from collections import Counter

from runtime import native
from savegame import validate_save
from tools.domain_terrain_test import TrailWalk, core, exits, gates, lua, placements, read, start, write


hub = 'liyue-harbor'
main = 'daily-liyue-cargo'
elite = 'daily-liyue-relics'
fields = {
    '64827': {'hilichurl': 36},
    '64828': {'hydro-slime': 18, 'dendro-fungus': 12, 'hilichurl': 6},
    '64829': {'cryo-slime': 30, 'hilichurl': 6},
    '64835': {'treasure-scout': 18, 'dendro-fungus': 18},
    '66770': {'hydro-slime': 24, 'hilichurl': 12},
    '66979': {'cryo-slime': 18, 'dendro-fungus': 12, 'hilichurl': 6},
}


def restore(state):
    checkpoint = validate_save(native(core.checkpoint(state)))
    return core.restore(lua.table_from(checkpoint, recursive=True), 12)


def progress(state):
    slots = {row.id: row.count for row in state.daily.ledger.activeSlots.values()}
    return slots[main], slots[elite]


def run():
    plan = read('design/world/placements/branch-02.json')['fields']
    rock_shields = {p['field_id'] for p in plan if any(r['monster_id'] == 'CHY-008' for r in p['regular_spawns'])}
    assert rock_shields == {'teyvat:64827', 'teyvat:64849'}
    assert ('liyue-wp-64827', 'liyue-wp-64849') in gates
    state = start(90, [f'liyue-wp-{number}' for number in fields], hub)
    core.dailyBind(state, 'd72ac5349dd6498f9e25ea3dfff820e1', 20801, None)
    for quest in (main, elite):
        core.action(state, 'daily_accept:' + quest)

    completed = []
    killed = 0
    for number, expected in fields.items():
        gate, stage = f'liyue-wp-{number}', f'branch-hunt-{number}'
        core.action(state, 'story_fast:' + gate)
        assert state.story.node == gate
        core.action(state, 'world_map_toggle')
        core.action(state, 'world_map_layer:hunt')
        core.action(state, 'world_map_select:' + stage)
        view = core.frame(state).worldMap
        assert view.guide.status == 'ready' and view.guide.stops[1].id == stage
        core.action(state, 'world_map_close')

        walk = TrailWalk(lua, core, state, gates, exits)
        for actor in state.actors.values():
            actor.inv = 1000
        walk.cross(stage)
        by_id = {r['id']: r for r in placements[stage]}
        enemies = list(state.enemies.values())
        runtime = Counter(by_id[e.spawnId]['art'] for e in enemies)
        assert runtime == expected and all(e.expRole == 'normal' for e in enemies)
        take = min(len(enemies), 200 - killed)
        for enemy in enemies[:take]:
            assert core.defeatEnemy(state, enemy, walk.actor.id)
        killed += take
        walk.cross(gate)
        state = restore(state)
        assert progress(state) == (killed, 0)
        completed.append(dict(stage=stage, arts=dict(runtime), defeated=take, restoredCount=killed))

    assert killed == 200
    core.action(state, 'story_fast:' + hub)
    assert state.story.node == hub
    for _ in range(2):
        core.action(state, 'daily_claim:' + main)
        core.dailySettle(state)
        state = restore(state)
        assert (state.daily.paidXp, state.daily.paidMora) == (4200, 760)
    return dict(scope='Prepared Lv90 and visited host waypoints. Lua guide, real gates and normal defeat settlement.',
                rockShieldFields=sorted(rock_shields), visits=completed,
                paidExp=state.daily.paidXp, paidMora=state.daily.paidMora, duplicatePayoutPrevented=True)


if __name__ == '__main__':
    write('evidence/chenyu-ecology-lua.json', run())
    print('Six hunt populations, gate routes and the 200-kill daily survived save and reload.')
