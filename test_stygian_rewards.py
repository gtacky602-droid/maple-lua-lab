"""Check the shared victory settlement across all seven fights and four difficulties."""
import json

from experience import BOSS_ARTIFACT_DRAFT, BOSS_REWARD_DRAFT, CAP, LEVELS, STYGIAN_MODE_IDS
from runtime import ROOT, native, runtime
from savegame import validate_save


specs = json.loads((ROOT / 'content/stygian-matches.json').read_text(encoding='utf8'))['matches']
nodes = {node['id']: node for node in
         json.loads((ROOT / 'content/story-graph.json').read_text(encoding='utf8'))['nodes']}
lua, core = runtime()
empty = lua.table()


def new_state(level):
    state = core.new(12)
    core.action(state, 'story_start')
    core.grantExp(state, LEVELS[level - 1]['maple_reference_total_exp_to_reach'], 'quest')
    return state


def checkpoint(state):
    return validate_save(native(core.checkpoint(state)))


def restore(saved):
    return core.restore(lua.table_from(saved, recursive=True), 12)


def reach_desk(state, match):
    spec = specs[match]
    core.enterStoryNode(state, spec['hub'])
    entrance = next(edge for edge in nodes[spec['hub']]['exits'] if edge['to'] == spec['node'])
    actor = state.actors[state.active]
    actor.x, actor.y = entrance['x'], entrance.get('y', 480)
    core.action(state, 'story_nearby_portal')
    return state.story.node == spec['node']


def start(state, match, mode, reward_set='troupe', part=None):
    if state.story.node != specs[match]['node'] and not reach_desk(state, match):
        return
    core.action(state, f'stygian_start:{match}:{mode}:{reward_set}' + (f':{part}' if part else ''))
    return state.endgameRun


# BOSS_FARM_REWARDS_V01 「幽境の激戦4段階」 at each fight's entry level, and
# BOSS_ARTIFACT_DROPS_V01 「幽境の激戦：4難度」 counts.
TIERS = dict(zip(STYGIAN_MODE_IDS, BOSS_REWARD_DRAFT['stygian_difficulties'], strict=True))
DROPS = dict(zip(STYGIAN_MODE_IDS, BOSS_ARTIFACT_DRAFT['stygian'], strict=True))
assert [DROPS[id]['items'] for id in STYGIAN_MODE_IDS] == [2, 3, 3, 4]
assert [DROPS[id]['rarity']['star5'] for id in STYGIAN_MODE_IDS] == [.75, .8, .9, .95]


def design_mora(level, id):
    per_minute = round(10 * level ** 1.3) * (50 if level < 100 else 55 if level < 140 else 60)
    tier = TIERS[id]
    return (int(per_minute * tier['stable_cycle_minutes'] + .5),
            int(per_minute * tier['first_bonus_mora_minutes'] + .5))


# The design table itself (Lv160/175/190/200) is reproduced by the same formula.
for id, tier in TIERS.items():
    assert design_mora(tier['enemy_level_proposal'], id) == (tier['repeat_mora'], tier['first_clear_mora_bonus'])


def totals(state):
    p = state.progression
    return (p.total, p.killXp, p.baseXp, p.overflowXp, p.questXp, state.mora)


def settle(state, run):
    # Each controller's fight has its own test. Supply its terminal state here
    # to exercise the actual settlement for all 28 mode combinations.
    run.boss.hp = 0
    core.step(state, 1 / 60, empty)
    assert run.status == 'clear'
    return native(core.frame(state).endgameRun.matchReward)


def assert_award(state, before, xp, mora):
    assert totals(state) == (
        before[0] + xp, before[1] + xp, before[2] + xp,
        before[3] + xp, before[4], before[5] + mora,
    )


checked = {}
for match, spec in specs.items():
    normal = spec['modes'][0]
    below = new_state(normal['level'] - 1)
    baseline = totals(below)
    assert start(below, match, normal['id']) is None
    assert totals(below) == baseline

    state = new_state(CAP)
    core.enterStoryNode(state, spec['hub'])
    core.action(state, 'world_map_boss:' + spec['node'])
    atlas = core.frame(state).worldMap
    assert atlas.selected.boss.id == spec['challenge']
    assert atlas.guide.status == 'ready' and len(atlas.guide.stops) == 1
    assert atlas.guide.stops[1].id == spec['node']
    core.action(state, 'world_map_close')
    for index, mode in reversed(list(enumerate(spec['modes']))):
        id = mode['id']
        key = f'{match}:{id}'
        level = mode['level']
        assert reach_desk(state, match)
        available = core.frame(state).stygianDesk.modes[index + 1]
        assert available.id == id and available.record is None
        pace = 50 if level < 100 else 55 if level < 140 else 60
        base_exp = LEVELS[level - 1]['normal_enemy_base_exp']
        repeat_xp = (base_exp * pace * (index + 3) * 9 + 5) // 10
        next_exp = LEVELS[min(level, CAP - 1) - 1]['required_exp_to_next']
        first_xp = (next_exp * (index + 3) + 50) // 100
        assert (available.xp, available.firstXp) == (repeat_xp, first_xp)
        assert first_xp > 0 and repeat_xp > 0
        repeat_mora, first_mora = design_mora(level, id)
        assert (available.mora, available.firstMora) == (repeat_mora, first_mora)
        count = DROPS[id]['items']
        assert available.artifacts.count == count and available.artifacts.star5 == DROPS[id]['rarity']['star5']
        floor = 5 if level >= 160 else 4
        assert available.firstFloor == floor
        part = (index + len(checked)) % 5 + 1

        before = totals(state)
        bag = len(state.inventory['items'])
        run = start(state, match, id, part=part)
        assert run is not None and run.firstSlot == part
        first = settle(state, run)
        assert first['first'] and first['xp'] == repeat_xp + first_xp
        assert first['mora'] == repeat_mora + first_mora
        assert_award(state, before, first['xp'], first['mora'])
        assert not any(state.endgame.stygian[f'{match}:{earlier["id"]}']
                       for earlier in spec['modes'][:index])
        assert len(state.inventory['items']) == bag + count + 1
        new_items = [state.inventory['items'][bag + n] for n in range(1, count + 2)]
        assert all(item.setId == 'troupe' and item.itemLv == mode['itemLevel'] for item in new_items)
        bonus = new_items[-1]
        assert bonus.slot == part and bonus.rarity >= floor
        assert first['firstArtifact']['chosen'] and first['firstArtifact']['slot'] == part
        assert len(first['artifacts']) == count + 1 and first['bag']
        for _ in range(8):
            core.step(state, 1 / 60, empty)
        assert_award(state, before, first['xp'], first['mora'])
        saved = checkpoint(state)
        assert saved['endgame']['stygian'][key]['clears'] == 1
        state = restore(saved)
        assert state.story.node == spec['hub'] and not state.endgameRun
        assert_award(state, before, first['xp'], first['mora'])

        before = totals(state)
        run = start(state, match, id, 'gladiator')
        repeat = settle(state, run)
        assert not repeat['first'] and repeat['xp'] == repeat_xp and repeat['mora'] == repeat_mora
        assert_award(state, before, repeat_xp, repeat_mora)
        assert state.endgame.stygian[key].clears == 2
        assert len(state.inventory['items']) == bag + 2 * count + 1
        assert 'firstArtifact' not in repeat and len(repeat['artifacts']) == count
        assert all(state.inventory['items'][bag + n].setId == 'gladiator'
                   for n in range(count + 2, 2 * count + 2))
        state = restore(checkpoint(state))
        checked[key] = dict(level=level, repeatXp=repeat_xp, firstXp=first_xp,
                            repeatMora=repeat_mora, firstMora=first_mora, artifacts=count,
                            firstSlot=part, firstRarity=bonus.rarity, firstRarityFloor=floor)

    baseline = totals(state)
    assert start(state, match, normal['id']) is not None
    core.action(state, 'endgame_exit')
    assert not state.endgameRun and totals(state) == baseline

past = checkpoint(new_state(CAP))
past['endgame'] = {'abyss': {}, 'bosses': {}, 'stygian': {
    'farka:normal': {'clears': 1, 'bestTicks': 30, 'companion': 'amber', 'mainSkill': 'normal'},
}}
old_save = restore(validate_save(past))
before = totals(old_save)
run = start(old_save, 'farka', 'normal')
repeat = settle(old_save, run)
assert not repeat['first'] and repeat['xp'] == checked['farka:normal']['repeatXp']
assert 'firstArtifact' not in repeat and len(repeat['artifacts']) == DROPS['normal']['items']
assert_award(old_save, before, repeat['xp'], repeat['mora'])

full = new_state(CAP)
run = start(full, 'beidou', 'normal')
for _ in range(80):
    assert core.giveArtifact(full, 1, 30, 3)
before = totals(full)
held = settle(full, run)
assert not held['bag']
assert_award(full, before, held['xp'], held['mora'])
# 2 regular + 1 first-clear item wait in town; none is discarded.
assert len(full.inventory.ground) == DROPS['normal']['items'] + 1
assert all(drop.item.setId == 'troupe' for drop in full.inventory.ground.values())
held_slot = held['firstArtifact']['slot']
assert held_slot == native(core.frame(full).endgameRun.matchReward)['firstArtifact']['slot']
reloaded = restore(checkpoint(full))
assert all(drop.zone == 'town' for drop in reloaded.inventory.ground.values())

timeout = new_state(CAP)
before = totals(timeout)
run = start(timeout, 'beidou', 'normal')
run.start = timeout.t - run.rules.limit
core.step(timeout, 1 / 60, empty)
assert run.status == 'failed' and totals(timeout) == before and timeout.endgame is None

result = dict(modes=checked, firstAndRepeatAfterReload=True, oldWinRetainsFirstClear=True,
              showRewardsBeforeEntry=True, appliesBaseExpAtCap=True, keepsExpAndArtifactWhenBagIsFull=True,
              noPayoutOnExitOrTimeout=True, atlasToEachDesk=True, hubPortalsUsed=True,
              moraFormula='round(10*L^1.3) * kills/min(L) * {3,4,5,6} min; first {1.5,2.5,3.5,5} min; L = entry level',
              artifactCounts=[2, 3, 3, 4], firstClearSlotChosen=True, overflowHeldInTown=True)
(ROOT / 'evidence/stygian-clear-rewards-lua.json').write_text(
    json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
print(f'{len(checked)} Stygian match/difficulty settlements passed, including repeat, import and capped EXP')
