"""Capture battle previews for Fontaine land legends on the earned Lv100 route."""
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


def build(source, lake=False):
    region = 'lake' if lake else 'dry'
    work = ROOT / 'work/fontaine-lake-legend-scenes' if lake else WORK
    rooms = read(f'sources/map-research/sites-fontaine-{region}-legends.json')['legends']
    specs = {b['id']: b for b in read('content/field-boss-spawns.json')['fieldBosses']}
    scenes = FieldBattleScenes(work)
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
    if not lake:
        unlock_lab(trip)

    routes = {}
    for room in rooms:
        spec, host, arena = specs[room['id']], room['host'], room['stage']
        approach = trip.travel(host)
        assert trip.state.endgame.bosses[spec['id']] is None
        (work / f'{arena}-ready.json').write_text(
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
            elif lake and cast.tick == moving['steps'][0]['first']:
                scenes.capture(at, 'first-strike', label+'・1段目の発動', moving['id'], cast.tick)
            elif cast.tick == second['first']:
                scenes.capture(at, 'second-strike', label+'・2段目の発動', moving['id'], cast.tick)
            elif cast.tick == second['after']:
                scenes.capture(at, 'recovery', label+'・反撃の隙', moving['id'], cast.tick)

        before = trip.totals() + (trip.state.mora,)
        slot = trip.state.fieldSlots[spec['id']]
        attacks = observe_moves(trip, slot, spec, capture)
        keys = ['warning', 'first-strike', 'second-strike', 'recovery'] if lake else ['warning', 'second-strike', 'recovery']
        assert list(scenes.views[arena]) == keys
        if lake:
            asset_prefix = f"{spec['art']}-field-"
            for key, pose in zip(keys, ('brace', 'strike', 'strike', 'brace'), strict=True):
                part, = scenes.views[arena][key]['parts']
                assert part['id'] == spec['id']
                assert part['file'] == f"{asset_prefix}{pose}-sprites-v{spec['artRevision']}.json", (key, part)
                gap = spec.get('warningNumberGap')
                if gap is not None and key in ('warning', 'first-strike'):
                    labels = [mark for mark in part['behind'] if mark['kind'] == 'text']
                    assert [mark['text'] for mark in labels] == ['1', '2']
                    assert abs(labels[0]['y'] - labels[1]['y']) >= max(16, gap)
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
        if not lake:
            assert trip.state.story.quests[QUEST].status == 'complete'
        routes[arena] = dict(route=[HUB,host,arena],entryWarp=host,saveKey=arena,
                             sourceSha256=trip.source,level=trip.state.progression.level,
                             equipment=gear,walkedApproach=[leg['id'] for leg in approach],
                             attacks=attacks,defeatXp=xp,defeatMora=spec['mora'],restoredClears=1)
        print(spec['name'], list(attacks), list(scenes.views[arena]), flush=True)

    assert len(routes) == len(rooms)
    scenes.write()
    (work / 'route.json').write_text(json.dumps(routes, ensure_ascii=False, indent=2)+'\n', 'utf8')
    if trip.reports:
        (work / 'quest.json').write_text(json.dumps(trip.reports, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', type=Path, default=SOURCE)
    parser.add_argument('--lake', action='store_true', help='Replay the two optional lake legends')
    args = parser.parse_args()
    build(args.from_save, lake=args.lake)
