"""Walk and capture the Chizhang rulers and Cineas in the standard Lua lab."""
from argparse import ArgumentParser
import json
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, read
from experience import LEVELS, RUNTIME_EXP
from runtime import runtime
from test_earned_night_trial_combat import defeat
from test_earned_nod_legend_phases import observe_moves
from test_earned_survey_itineraries import SurveyJourney, quests

WORK = ROOT / 'work/chenyu-cineas-scenes'
CHIZHANG_SAVE = ROOT / 'work/fontaine-fresh-route/natlan-ready-save.json'
CINEAS_SAVE = ROOT / 'evidence/snez-revisit-save.json'
SEA, WEST, EAST = 'bygone-camp', 'bygone-wp-68604', 'bygone-wp-68605'
QUEST = 'fon-mapped-bygone-current'


def open_cineas(trip, host, arena):
    assert not trip.state.story.quests[QUEST]
    trip.travel(SEA)
    trip.act('story_accept:'+QUEST)
    gates = {}
    for number, objective in enumerate(quests[QUEST]['itinerary'], 1):
        if objective['kind'] == 'inspect':
            trip.mark(QUEST, number)
        else:
            path, = trip.travel(objective['node'])
            assert path['from'] == objective['from']
            if (path['from'], path['id']) in ((WEST, EAST), (EAST, WEST)):
                gates[path['from']] = path['previewY']
        assert trip.state.story.quests[QUEST].count == number
    assert gates == {WEST: 245, EAST: 390}
    trip.travel(host)
    trip.confirm_lock(arena, '依頼')
    trip.warp(SEA)
    trip.report(QUEST)
    trip.restore()
    assert trip.state.story.quests[QUEST].status == 'complete'
    trip.warp('fontaine-hub')
    return dict(gateDepths=gates, lockedBeforeReport=trip.locks[-1],
                report=trip.reports[-1], reportRestored=True)


def replay(scenes, spec, host, source, *, sea):
    hub = 'fontaine-hub' if sea else 'liyue-harbor'
    trip = SurveyJourney(source.resolve(), runtime(), select_traveler=True)
    assert trip.state.progression.level == (160 if sea else 100)
    trip.warp(hub)
    arena = spec['node']
    if sea:
        quest = open_cineas(trip, host, arena)
    else:
        # Use the same earned flower and plume as the Fontaine land-legend replay.
        for slot, cap in ((1, 60), (2, 31)):
            items = (i for i in trip.state.inventory['items'].values()
                     if i.slot == slot and i.owner in (0, 1) and i.itemLv <= cap)
            item = max(items, key=trip.core.artifactStats)
            trip.act(f'artifact_equip:{item.id}')
            assert item.owner == 1
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    equipment = dict(maxHp=trip.actor.maxhp, attack=trip.actor.atk,
                     weapon=trip.core.equippedWeapon(trip.state, 'traveler'))
    approach = trip.travel(host)
    assert not trip.state.endgame.bosses[spec['id']]
    checkpoint = trip.snapshot()
    resumed = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12).story.node
    assert resumed in (hub, host, 'chenyu-camp', SEA), (host, resumed)
    (WORK/f'{arena}-ready.json').write_text(json.dumps(checkpoint, ensure_ascii=False)+'\n', 'utf8')
    portal, = trip.travel(arena)
    assert portal['from'] == host and not trip.state.storySwimming
    dash, pair = spec['moves'][0], spec['moves'][-1]
    first, second = pair['steps']
    expected_colors = ['hydro', 'hydro'] if sea else ['pyro', 'cryo']

    def capture(at, cast):
        key, label = None, None
        if cast.move.id == dash['id']:
            stride, = dash['steps']
            if cast.tick == (stride['first'] + stride['after'])//2:
                key, label = 'dash', dash['title']+'・移動中'
        elif cast.move.id == pair['id']:
            if cast.tick < first['first']:
                key, label = 'warning', pair['title']+'・二段の予告'
            elif cast.tick == first['first']:
                key, label = 'first-strike', pair['title']+('・1段目の発動' if sea else '・移即の炎')
            elif cast.tick == second['first']:
                key, label = 'second-strike', pair['title']+('・2段目の発動' if sea else '・天虞の氷')
            elif cast.tick == second['after']:
                key, label = 'recovery', pair['title']+'・反撃の隙'
        if key:
            scenes.capture(at, key, label, cast.move.id, cast.tick)
            if key == 'warning':
                assert [strike.owner.element for strike in cast.strikes.values()] == expected_colors

    before = trip.totals()
    mora = trip.state.mora
    slot = trip.state.fieldSlots[spec['id']]
    attacks = observe_moves(trip, slot, spec, capture)
    views = scenes.views[arena]
    assert set(views) == {'dash','warning','first-strike','second-strike','recovery'}
    active = {}
    for key, index in [('first-strike', 0), ('second-strike', 1)]:
        parts = views[key]['parts']
        attacker = parts[0 if sea else index]
        art = spec['art'] if sea or index == 0 else spec['partner']['art']
        assert Path(attacker['file']).name == f"{art}-field-strike-sprites-v{spec['artRevision']}.json"
        if not sea:
            assert '-field-brace-' in parts[1-index]['file']
        active[key] = dict(subject=attacker['name'], element=expected_colors[index], file=attacker['file'])
    if not sea:
        assert slot.enemy.hp == slot.enemy.fieldPartner.hp == spec['hp']
    defeat(trip, slot, before[2])
    if not sea:
        assert slot.enemy.hp == slot.enemy.fieldPartner.hp == 0
    level_factor = 1 if sea else RUNTIME_EXP['gap']['player_higher_by_5_to_10']
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp'] * RUNTIME_EXP['roles']['field_boss'] * level_factor + .5)
    assert trip.totals() == (before[0]+1, before[1]+xp, before[2]), (arena, trip.totals(), before, xp)
    assert trip.state.mora == mora+spec['mora']
    trip.travel(host)
    trip.warp(hub)
    trip.restore()
    assert trip.state.endgame.bosses[spec['id']].clears == 1
    if sea:
        assert trip.state.story.quests[QUEST].status == 'complete'
    print(spec['name'], list(attacks), list(views), 'clear restored', flush=True)
    return dict(route=[resumed,host,arena], entryWarp=host, saveKey=arena,
                sourceSha256=trip.source, level=trip.state.progression.level, equipment=equipment,
                walkedApproach=[s['id'] for s in approach], attacks=attacks, orderedAttackers=active,
                defeatXp=xp, defeatMora=spec['mora'], restoredClears=1, **({'quest': quest} if sea else {}))


def build(chizhang_save, cineas_save):
    specs = {b['id']: b for b in read('content/field-boss-spawns.json')['fieldBosses']}
    arena_rows = read('sources/map-research/sites-branch-hunts.json')['legends']
    # The branch legends use the same packed grids in the runtime archive and here.
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    result = {}
    for row in arena_rows:
        sea = row['prerequisite'] == QUEST
        result[row['stage']] = replay(scenes, specs[row['id']], row['host'],
                                      cineas_save if sea else chizhang_save, sea=sea)
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--chizhang-save', type=Path, default=CHIZHANG_SAVE)
    parser.add_argument('--cineas-save', type=Path, default=CINEAS_SAVE)
    args = parser.parse_args()
    build(args.chizhang_save, args.cineas_save)
