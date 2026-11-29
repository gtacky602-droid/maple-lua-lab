"""Replay the six active Nod-Krai legends and capture both attacks in the atlas."""
import json
from argparse import ArgumentParser
from pathlib import Path

from experience import LEVELS, RUNTIME_EXP
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_night_trial_combat import defeat
from test_earned_nod_legend_phases import CASES, observe_moves
from test_earned_survey_itineraries import SurveyJourney, quests

WORK = ROOT / 'work/nod-legend-scenes'
SURVEY = 'nod-north-landmark-round'
NORTH = (
    ('legend-nod_hexadecatonic_mandragora', 'nod-wp-92875', 'coast'),
    ('legend-nod_hiljetta', 'nod-wp-92879', 'peninsula'),
    ('legend-nod_homesick_lone_wolf', 'nod-wp-92889', 'ridge'),
)
STRIKES = ('first-strike', 'second-strike', 'third-strike')
RIDGE_SHELVES = ((570, 412), (836, 345))


def fight(trip, spec, scenes, browser_path, *, warp=None, shelves=()):
    arena = spec['node']
    checkpoint = trip.snapshot()
    restored = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12).story.node
    route = [restored, *browser_path, arena]
    (scenes.work / f'{arena}-ready.json').write_text(
        json.dumps(checkpoint, ensure_ascii=False) + '\n', 'utf8')
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    entrance = trip.travel(arena)
    slot = trip.state.fieldSlots[spec['id']]
    assert not trip.state.endgame.bosses[spec['id']]
    before, mora = trip.totals(), trip.state.mora
    moves = {move['id']: move for move in spec['moves']}

    def capture(at, cast):
        move, tick = moves[cast.move.id], cast.tick
        windows, title = move['steps'], move['title']
        single = len(windows) == 1
        prefix = 'signature-' if single else ''
        if tick == windows[0]['first'] - 1:
            scenes.capture(at, prefix+'warning', title+'・予告', move['id'], tick)
        elif tick == windows[-1]['after']:
            scenes.capture(at, prefix+'recovery', title+'・反撃の隙', move['id'], tick)
        else:
            for index, window in enumerate(windows):
                if tick == window['first']:
                    key = 'signature' if single else STRIKES[index]
                    label = title+'・発動' if single else title+f'・{index + 1}段目の発動'
                    scenes.capture(at, key, label, move['id'], tick)

    attacks = observe_moves(trip, slot, spec, capture)
    assert len(scenes.views[arena]) == sum(2 + len(move['steps']) for move in moves.values())
    defeat(trip, slot, before[2])
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp'] * RUNTIME_EXP['roles']['field_boss'] + .5)
    assert trip.totals() == (before[0]+1, before[1]+xp, before[2])
    assert trip.state.mora == mora + spec['mora']
    assert slot.phase == 'cleared' and trip.state.endgame.bosses[spec['id']].clears == 1
    print(spec['name'], list(attacks), len(scenes.views[arena]), 'live scenes', flush=True)
    stats = dict(attack=trip.actor.atk, maxHp=trip.actor.maxhp)
    return dict(route=route, saveKey=arena, directScene='second-strike',
                **({'entryWarp': warp} if warp else {}),
                **({'entryShelves': shelves} if shelves else {}),
                sourceSha256=trip.source, playerLevel=trip.state.progression.level,
                bossLevel=spec['level'], entrance=entrance, stats=stats, moves=attacks,
                reward=dict(xp=xp, mora=spec['mora']))


def gated(trip, spec, quest, locked, scenes):
    hub = quests[quest]['hub']
    trip.warp(hub)
    assert not trip.state.story.quests[quest]
    trip.act('story_accept:'+quest)
    approach, = spec['entryThrough']
    legs = trip.travel(approach)
    itinerary = quests[quest]['itinerary']
    gate = trip.guide(spec['node'])
    assert gate['status'] == 'blocked' and locked in gate['reason']
    bridge = itinerary[-1].get('bridge')

    def bridge_present():
        return any(p.x == bridge['x'] and p.y == bridge['y'] and p.w == bridge['w']
                   for p in trip.state.platforms.values())

    if bridge:
        assert not bridge_present()
    else:
        trip.confirm_lock(spec['node'], locked)
    touches = []
    for index, mark in enumerate(itinerary, 1):
        trip.approach(mark['x'], mark.get('y', 480), quest)
        actions = mark.get('reflect', {}).get('align', 1)
        for _ in range(actions):
            trip.act('story_collect')
        assert trip.state.story.quests[quest].count == index
        touches.append(actions)
    assert trip.guide(spec['node'])['status'] == 'ready'
    if bridge:
        assert bridge_present()
    host = legs[-1]['from']
    row = fight(trip, spec, scenes, [host, approach], warp=host)
    trip.travel(approach)
    trip.warp(hub)
    trip.report(quest)
    trip.restore()
    assert trip.state.story.quests[quest].status == 'complete'
    assert trip.state.endgame.bosses[spec['id']].clears == 1
    return dict(row, questRoute=legs, blockedReason=gate['reason'], locks=trip.locks,
                interactions=touches, **({'mirrorBridgeBuilt': True} if bridge else {}), restoredClears=1,
                reports=trip.reports)


def northern(trip, specs, scenes):
    hub = quests[SURVEY]['hub']
    trip.travel(hub)
    assert not trip.state.story.quests[SURVEY]
    trip.act('story_accept:'+SURVEY)
    paths = {path['id']: path['steps'][0] for path in quests[SURVEY]['paths']}
    rows = {}
    for id, host, path in NORTH:
        spec, step = specs[id], paths[path]
        approach, = spec['entryThrough']
        assert approach == step['node'] and not trip.state.story.quests[SURVEY].pathProgress[path].count
        trip.travel(host)
        trip.cross(approach)
        trip.approach(step['x'], step.get('y', 480), SURVEY)
        trip.act('story_collect')
        assert trip.state.story.quests[SURVEY].pathProgress[path].count == 1
        row = fight(trip, spec, scenes, [host, approach], warp=host,
                    shelves=RIDGE_SHELVES if path == 'ridge' else ())
        trip.cross(approach)
        trip.warp(hub)
        trip.restore()
        assert trip.state.story.quests[SURVEY].pathProgress[path].count == 1
        assert trip.state.endgame.bosses[id].clears == 1
        rows[spec['node']] = dict(row, surveyed=step['name'], surveyPath=path, restoredClears=1)
    assert trip.state.story.quests[SURVEY].count == quests[SURVEY]['goal']
    trip.report(SURVEY)
    trip.restore()
    assert trip.state.story.quests[SURVEY].status == 'complete'
    for id, _, _ in NORTH:
        assert trip.state.endgame.bosses[id].clears == 1
    rows[spec['node']]['reports'] = trip.reports
    return rows


def build(save_dir):
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    specs = {spec['id']: spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    engine = runtime()

    def journey(level):
        trip = SurveyJourney((save_dir / f'hunt-lv{level}.json').resolve(), engine,
                             select_traveler=True)
        assert trip.state.progression.level == level
        return trip

    rows = {specs[id]['node']: gated(journey(level), specs[id], quest, lock, scenes)
            for id, quest, level, lock in CASES}
    rows.update(northern(journey(140), specs, scenes))
    scenes.write()
    (WORK / 'route.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-dir', type=Path, default=ROOT/'work/earned-nod-snow-border')
    build(parser.parse_args().save_dir)
