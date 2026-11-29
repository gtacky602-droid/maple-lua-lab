"""Walk the six snow legend routes from earned saves and record live battle poses."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_natlan_entry_legend_scenes import battle_scenes, defeat_encounter
from experience import LEVELS, RUNTIME_EXP
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_survey_itineraries import SurveyJourney, quests

WORK = ROOT/'work/snez-legend-scenes'
TOWN, CAMP = 'snezhnaya-hub', 'novokichev-camp'
BOUTS = 'sne-snow-sculptor-bouts'
CAVERN = 'sne-svetloredovka-cavern-check'
MICE = 'sne-rescue-three-mice'
TREE = 'sne-crystal-stream-survey'
LANTERN = 'sne-suspicious-lantern'
DOMAIN = 'sites-hunt-100707'
CASES = (
    ('churin', 'sne-wp-100697', BOUTS, 'earned-white-pass-snow/complete.json', 153),
    ('bandersnatch', 'sne-wp-100658', CAVERN, 'earned-white-pass-summit/summit-ready.json', 156),
    ('furiosa', 'sne-wp-100695', None, 'earned-white-pass-summit/summit-complete.json', 158),
    ('ancient_ironquill', 'sne-wp-106194', MICE, 'earned-white-pass-summit/complete.json', 160),
    ('elder_blighttree', 'sne-wp-106186', TREE, 'earned-aurora-cap/lv200-save.json', 200),
    ('rowdy_beast_host', 'sne-wp-106186', LANTERN, 'earned-aurora-cap/lv200-save.json', 200),
)


def accept(trip, quest):
    assert not trip.state.story.quests[quest]
    trip.act('story_accept:'+quest)
    assert trip.state.story.quests[quest].count == 0


def solo_inputs(trip):
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')


def open_route(trip, spec, host, quest):
    arena, path = spec['node'], spec['entryThrough']
    solo_inputs(trip)
    trip.travel(host)
    guide = trip.guide(arena)
    assert guide['status'] == ('blocked' if quest else 'ready')
    assert [stop['id'] for stop in guide['stops']] == [*path, arena]
    evidence = dict(initialGuide=guide)
    trip.cross(path[0])
    if not quest:
        trip.confirm_lock(DOMAIN, '159')
        assert not trip.state.story.visited[DOMAIN]
        return dict(evidence, domainLv159Blocked=True)

    if quest == BOUTS:
        trip.confirm_lock(path[1], '案内役')
    elif quest != LANTERN:
        locked_target = path[1] if quest == TREE else arena
        reason = {CAVERN:'操作盤', MICE:'三匹', TREE:'水位表'}[quest]
        trip.confirm_lock(locked_target, reason)

    for index, mark in enumerate(quests[quest]['itinerary'], 1):
        if trip.state.story.node != mark['node']:
            trip.travel(mark['node'])
        if mark['kind'] == 'kill':
            next_node = path[index] if index < len(path) else arena
            trip.confirm_lock(next_node, '弟子' if index == 2 else 'ブラーギン')
            enemy, = [unit for unit in trip.state.enemies.values() if unit.spawnId == mark['enemy']]
            trip.fight([enemy], trip.totals())
            assert trip.state.story.quests[quest].count == index
        else:
            trip.mark(quest, index)
        if quest in (BOUTS, MICE) and index == 2:
            trip.restore()
            solo_inputs(trip)
            assert trip.state.story.quests[quest].count == index
            if trip.state.story.node != host:
                trip.warp(host)
            trip.travel(mark['node'])
            if quest == BOUTS:
                assert not list(trip.state.enemies.values())
            evidence['restoredQuestSteps'] = index
    assert trip.state.story.node == path[-1]
    assert trip.guide(arena)['status'] == 'ready'
    return evidence


def replay(trip, spec, scenes, host, quest):
    arena, path = spec['node'], spec['entryThrough']
    level, start = trip.state.progression.level, trip.state.story.node
    hub = quests[quest]['hub'] if quest else TOWN
    if trip.state.story.visited[hub]:
        trip.warp(hub)
    else:
        trip.travel(hub)
    if quest == LANTERN:
        # North of the mining junction opens through the water gauge investigation.
        accept(trip, TREE)
        trip.travel(host)
        trip.cross(path[0])
        trip.confirm_lock(path[1], '水位表')
        trip.mark(TREE, 1)
        trip.warp(hub)
    if quest:
        accept(trip, quest)
    gate = open_route(trip, spec, host, quest)

    checkpoint = trip.snapshot()
    restored = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12).story.node
    (WORK/f'{arena}-ready.json').write_text(json.dumps(checkpoint, ensure_ascii=False)+'\n', 'utf8')
    actor_stats = dict(attack=trip.actor.atk, maxHp=trip.actor.maxhp)
    solo_inputs(trip)
    trip.travel(arena)
    slot = trip.state.fieldSlots[spec['id']]
    assert not trip.state.endgame.bosses[spec['id']]
    before, mora = trip.totals(), trip.state.mora
    attacks = battle_scenes(trip, spec, slot, scenes, full_phase_cues=True)
    members_after = defeat_encounter(trip, spec, slot, before, mora)
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp']*RUNTIME_EXP['roles']['field_boss']+.5)
    assert trip.totals() == (before[0]+1,before[1]+xp,before[2])
    assert slot.phase == 'cleared' and trip.state.mora == mora+spec['mora']
    trip.cross(path[-1])
    trip.warp(hub)
    if quest:
        trip.report(quest)
    trip.restore()
    assert trip.state.endgame.bosses[spec['id']].clears == 1
    assert not quest or trip.state.story.quests[quest].status == 'complete'
    print(spec['name'], list(attacks), len(scenes.views[arena]), 'live scenes', flush=True)
    return dict(route=[restored, host, *path, arena], entryWarp=host, saveKey=arena,
                sourceSha256=trip.source, saveStart=start, playerLevel=level, bossLevel=spec['level'],
                stats=actor_stats, restoredClears=1, reward=dict(xp=xp,mora=spec['mora']),
                moves=attacks, gate=gate, locks=trip.locks, reports=trip.reports,
                **({'hpAfterEachDefeat':members_after} if members_after else {}))


def build(save_root):
    specs = {spec['id']: spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    rows, engine = {}, runtime()
    for suffix, host, quest, filename, level in CASES:
        spec = specs['legend-snez_'+suffix]
        trip = SurveyJourney((save_root/filename).resolve(), engine, select_traveler=True)
        assert trip.state.progression.level == level
        rows[spec['node']] = replay(trip, spec, scenes, host, quest)
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root', type=Path, default=ROOT/'work')
    build(parser.parse_args().save_root)
