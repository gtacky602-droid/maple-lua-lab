"""Capture battle previews for Fontaine's five land legends on the earned Lv100 route."""
from argparse import ArgumentParser
import json
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, read
from experience import LEVELS, RUNTIME_EXP
from runtime import runtime
from test_earned_night_trial_combat import defeat
from test_earned_nod_legend_phases import observe_moves
from test_earned_survey_itineraries import SurveyJourney

HUB, CAPE, CAVE = 'fontaine-hub', 'fon-wp-55770', 'fon-wp-55768'
QUEST, LAB = 'fon-hidden-lab-access', 'deianeira-legend-lab'
WORK = ROOT / 'work/fontaine-land-legend-scenes'
SOURCE = ROOT / 'work/fontaine-fresh-route/natlan-ready-save.json'


def unlock_lab(trip):
    assert not trip.state.story.quests[QUEST]
    trip.act('story_accept:' + QUEST)
    trip.travel(CAPE)
    trip.travel(CAVE)
    assert trip.state.storySwimming and trip.state.story.quests[QUEST].count == 1
    trip.confirm_lock(LAB, '依頼')
    trip.mark(QUEST, 2)
    trip.travel(CAPE)
    assert trip.state.story.quests[QUEST].count == 3
    trip.warp(HUB)
    trip.report(QUEST)
    trip.restore()
    assert trip.state.story.quests[QUEST].status == 'complete'


def build(source):
    rooms = read('sources/map-research/sites-fontaine-dry-legends.json')['legends']
    specs = {b['id']: b for b in read('content/field-boss-spawns.json')['fieldBosses']}
    scenes = FieldBattleScenes(WORK)
    trip = SurveyJourney(source.resolve(), runtime(), select_traveler=True)
    assert trip.state.progression.level == 100
    trip.warp(HUB)
    # Use the same earned flower and plume as the Fontaine underwater replay.
    for slot, cap in ((1, 60), (2, 31)):
        items = (i for i in trip.state.inventory['items'].values()
                 if i.slot == slot and i.owner in (0, 1) and i.itemLv <= cap)
        item = max(items, key=trip.core.artifactStats)
        trip.act(f'artifact_equip:{item.id}')
        assert item.owner == 1
    gear = dict(maxHp=trip.actor.maxhp, attack=trip.actor.atk)
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    unlock_lab(trip)

    routes = {}
    for room in rooms:
        spec, host, arena = specs[room['id']], room['host'], room['stage']
        approach = trip.travel(host)
        assert trip.state.endgame.bosses[spec['id']] is None
        (WORK / f'{arena}-ready.json').write_text(
            json.dumps(trip.snapshot(), ensure_ascii=False)+'\n', 'utf8')
        portal, = trip.travel(arena)
        assert portal['from'] == host and not trip.state.storySwimming
        moving = next(m for m in spec['moves'] if len(m['steps']) == 2)
        second = moving['steps'][1]

        def capture(at, cast):
            if cast.move.id != moving['id']:
                return
            label = moving['title']
            if cast.tick < moving['steps'][0]['first']:
                scenes.capture(at, 'warning', label+'・二段の予告', moving['id'], cast.tick)
            elif cast.tick == second['first']:
                scenes.capture(at, 'second-strike', label+'・2段目の発動', moving['id'], cast.tick)
            elif cast.tick == second['after']:
                scenes.capture(at, 'recovery', label+'・反撃の隙', moving['id'], cast.tick)

        before = trip.totals() + (trip.state.mora,)
        slot = trip.state.fieldSlots[spec['id']]
        attacks = observe_moves(trip, slot, spec, capture)
        assert list(scenes.views[arena]) == ['warning', 'second-strike', 'recovery']
        defeat(trip, slot, before[2])
        xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp'] * RUNTIME_EXP['roles']['field_boss'] + .5)
        assert trip.totals() == (before[0]+1, before[1]+xp, before[2])
        assert trip.state.mora - before[3] == spec['mora']
        trip.travel(host)
        if arena == LAB:
            assert trip.state.storySwimming and trip.actor.y == portal['previewY']
        trip.warp(HUB)
        trip.restore()
        assert trip.state.endgame.bosses[spec['id']].clears == 1
        assert trip.state.story.quests[QUEST].status == 'complete'
        routes[arena] = dict(route=[HUB,host,arena],entryWarp=host,saveKey=arena,
                             sourceSha256=trip.source,level=trip.state.progression.level,
                             equipment=gear,walkedApproach=[leg['id'] for leg in approach],
                             attacks=attacks,defeatXp=xp,defeatMora=spec['mora'],restoredClears=1)
        print(spec['name'], list(attacks), list(scenes.views[arena]), flush=True)

    assert len(routes) == 5
    scenes.write()
    (WORK / 'route.json').write_text(json.dumps(routes, ensure_ascii=False, indent=2)+'\n', 'utf8')
    (WORK / 'quest.json').write_text(json.dumps(trip.reports, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    build(parser.parse_args().from_save)
