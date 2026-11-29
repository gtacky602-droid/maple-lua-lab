"""Walk the four remaining legend routes and record their live attack scenes."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_natlan_entry_legend_scenes import battle_scenes
from experience import LEVELS, RUNTIME_EXP
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_branch_quests import FROST, SURVEY, TRIAL, frostmoon
from test_earned_night_trial_combat import defeat
from test_earned_survey_itineraries import SurveyJourney

WORK = ROOT/'work/final-legend-scenes'
CHUR = 'legend-mondstadt_churldric'
MAHA = 'legend-mondstadt_maha_vasudevayaputra'
SKY, SKY_HOST, SKY_QUEST = 'nat-sky-camp', 'nat-wp-96377', 'sky-pavilion-notes'
DORN = 'dornman-camp'
DORN_ROUTE = ('mond-wp-95782', 'mond-wp-95795', 'mond-wp-95794', 'mond-wp-95793', 'mond-wp-95792')
FROST_HOSTS = {'frost-prism-slime-basin': 'frost-wp-99287',
               'frost-mushteshir-inner-chamber': 'frost-wp-99306'}
SOURCES = {
    175:'earned-seven-strike/lv175-save.json',
    185:'earned-postgame-goal/lv185-save.json',
    190:'earned-postgame-goal/lv190-save.json',
}


def capture(trip, spec, scenes, route):
    arena = spec['node']
    checkpoint = trip.snapshot()
    restored = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12).story.node
    (WORK/f'{arena}-ready.json').write_text(json.dumps(checkpoint, ensure_ascii=False)+'\n', 'utf8')
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    level, gear = trip.state.progression.level, dict(attack=trip.actor.atk, maxHp=trip.actor.maxhp)
    entry = trip.travel(arena)
    slot = trip.state.fieldSlots[spec['id']]
    assert not trip.state.endgame.bosses[spec['id']]
    before, mora = trip.totals(), trip.state.mora
    moves = battle_scenes(trip, spec, slot, scenes, full_phase_cues=True)
    defeat(trip, slot, before[2])
    assert 0 <= level-spec['level'] <= 4
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp']*RUNTIME_EXP['roles']['field_boss']+.5)
    assert trip.totals() == (before[0]+1,before[1]+xp,before[2])
    assert slot.phase == 'cleared' and trip.state.mora == mora+spec['mora']
    print(spec['name'], list(moves), len(scenes.views[arena]), 'live scenes', flush=True)
    return dict(sourceSha256=trip.source, playerLevel=level, bossLevel=spec['level'],
                stats=gear, moves=moves, entry=entry, route=[restored,*route,arena],
                entryWarp=route[0], saveKey=arena, reward=dict(xp=xp,mora=spec['mora']))


def churldric(trip, spec, scenes):
    start = trip.travel(DORN)
    route = [DORN,*DORN_ROUTE,*spec['entryThrough']]
    trips = []
    for from_node, node in zip(route, route[1:]):
        view = trip.guide(node)
        first = view['stops'][0]
        assert view['status'] == 'ready' and first['id'] == node and first['from'] == from_node
        trip.cross(node, first.get('gateX'))
        trips.append(first)
    assert [leg['id'] for leg in trips if leg['mode'] == 'boat'] == ['mond-wp-95793']
    assert trip.guide(spec['node'])['status'] == 'ready'
    record = capture(trip,spec,scenes,route)
    trail, = spec['entryThrough']
    trip.cross(trail)
    assert trip.actor.y == 406
    trip.cross(DORN_ROUTE[-1])
    assert trip.actor.y == 388
    trip.cross(DORN_ROUTE[-2])
    back = trip.travel('mond-wp-95794')
    assert back[0]['mode'] == 'boat'
    trip.warp(DORN)
    trip.restore()
    assert trip.state.endgame.bosses[CHUR].clears == 1
    return dict(record, entryRide='boat', approachingPort=start, bayCrossing=trips, bayReturn=back,
                restoredClears=1, reports=trip.reports)


def maha(trip, spec, scenes):
    trip.travel(SKY)
    assert not trip.state.story.quests[SKY_QUEST]
    trip.act('story_accept:'+SKY_QUEST)
    walk = trip.travel(SKY_HOST)
    corridor, = spec['entryThrough']
    descent = trip.travel(corridor)
    assert descent[-1]['mode'] == 'lift'
    trip.mark(SKY_QUEST, 1)
    trip.mark(SKY_QUEST, 2)
    trip.confirm_lock(spec['node'], 'マーダヴァ')
    trip.restore()
    assert trip.state.story.quests[SKY_QUEST].count == 2
    trip.warp(SKY_HOST)
    trip.travel(corridor)
    trip.mark(SKY_QUEST, 3)
    record = capture(trip,spec,scenes,[SKY_HOST,corridor])
    trip.cross(corridor)
    assert trip.actor.y == 409
    ascent = trip.travel(SKY_HOST)
    assert ascent[-1]['mode'] == 'lift' and trip.actor.y == 365
    trip.warp(SKY)
    trip.report(SKY_QUEST)
    trip.restore()
    assert trip.state.endgame.bosses[MAHA].clears == 1
    assert trip.state.story.quests[SKY_QUEST].status == 'complete'
    return dict(record, entryRide='lift', routeToLookout=walk, descent=descent, ascent=ascent, surveyRestoredAt=2,
                locks=trip.locks, restoredClears=1, reports=trip.reports)


def build(save_root):
    engine = runtime()
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    specs = {spec['id']: spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}

    def load(level):
        trip = SurveyJourney((save_root/SOURCES[level]).resolve(), engine, select_traveler=True)
        assert trip.state.progression.level == level
        return trip

    rows = {}
    for id, level, replay in ((CHUR,175,churldric),(MAHA,185,maha)):
        spec = specs[id]
        rows[spec['node']] = replay(load(level),spec,scenes)

    def frost_encounter(trip, node, id):
        spec, host = specs[id], FROST_HOSTS[node]
        trail, = spec['entryThrough']
        if trip.state.story.node != trail:
            trip.travel(host)
            trip.travel(trail)
        rows[node] = capture(trip,spec,scenes,[host,trail])

    trip = load(190)
    assert all(not trip.state.story.quests[id] for id in (SURVEY,TRIAL))
    proof = frostmoon(trip, level=190, fight_legend=frost_encounter,
                      first_trial_checkpoint=WORK/'frost-first-trial-ready.json')
    assert [report['quest'] for report in proof['reports']] == [SURVEY,TRIAL]
    assert [leg['gateX'] for leg in proof['testedExitChoices']] == [94,1460,94,1460]
    for node, id in zip(FROST_HOSTS, (SURVEY,TRIAL), strict=True):
        rows[node].update(restoredClears=1, reports=[report for report in proof['reports'] if report['quest']==id])
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', 'utf8')
    (WORK/'frostmoon.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root', type=Path, default=ROOT/'work')
    build(parser.parse_args().save_root)
