"""Replay the remaining six Natlan legends and capture their battle scenes."""
import json

from field_battle_scenes import ROOT, FieldBattleScenes, read
from build_natlan_entry_legend_scenes import battle_scenes, defeat_encounter
from experience import LEVELS, RUNTIME_EXP
from runtime import runtime
from test_earned_night_trial_combat import HUB
from test_earned_survey_itineraries import SurveyJourney, nodes

WORK = ROOT/'work/natlan-final-legend-scenes'
PORT_SAVE = ROOT/'work/earned-natlan-port/lv120.json'
COAST_SAVE = ROOT/'work/nod-light-scenes/nightmare-ready.json'
ISLAND_SAVE = ROOT/'work/cap-fresh-route/lv180-save.json'
SIGNS, SURVEY = 'natlan-seaward-signs', 'natlan-southern-trail-survey'
SPIRITWAY = 'ochka-floating-island-spiritway'
DOCK, SHORE, LANDING = 'ochkanatlan-dock', 'ochka-bronzelock-device-shore', 'ochka-bronzelock-floating-landing'


def ready(source, engine, level):
    trip = SurveyJourney(source, engine, select_traveler=True)
    assert trip.state.progression.level == level
    trip.warp(HUB)
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    return trip


def fight_arena(trip, spec, path, scenes):
    arena, host = spec['node'], path[-1]
    assert trip.state.story.node == host and trip.state.holdAllyFire
    level = trip.state.progression.level
    assert spec['level'] <= level <= spec['level']+4
    checkpoint = trip.snapshot()
    resumed = trip.core.restore(trip.lua.table_from(checkpoint,recursive=True),12).story.node
    (WORK/f'{arena}-ready.json').write_text(json.dumps(checkpoint,ensure_ascii=False)+'\n','utf8')
    leg, = trip.travel(arena)
    assert leg['from'] == host
    slot = trip.state.fieldSlots[spec['id']]
    assert trip.state.endgame.bosses[spec['id']] is None
    before, mora = trip.totals(), trip.state.mora
    stats = dict(maxHp=trip.actor.maxhp, attack=trip.actor.atk)
    attacks = battle_scenes(trip,spec,slot,scenes)
    split_hp = defeat_encounter(trip,spec,slot,before,mora)
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp']*RUNTIME_EXP['roles']['field_boss']+.5)
    assert trip.totals()==(before[0]+1,before[1]+xp,before[2]) and trip.state.mora==mora+spec['mora']
    assert slot.phase=='cleared' and trip.state.endgame.bosses[spec['id']].clears==1
    trip.travel(host)
    print(spec['name'],list(attacks),len(scenes.views[arena]),'clear',flush=True)
    return dict(route=[resumed,*path,arena],entryWarp=path[0],saveKey=arena,sourceSha256=trip.source,
                playerLevel=level,bossLevel=spec['level'],stats=stats,returnHeight=trip.actor.y,
                attacks=attacks,xp=xp,mora=spec['mora'],
                **({'hpAfterEachDefeat':split_hp} if split_hp else {}))


def verify_restore(trip, specs, rows, arenas):
    trip.restore()
    for arena in arenas:
        assert trip.state.endgame.bosses[specs[arena]['id']].clears==1
        rows[arena]['restoredClears']=1
    assert all(trip.state.story.quests[r['quest']].status=='complete' for r in trip.reports)


def open_spiritway(trip):
    trip.travel(DOCK)
    assert not trip.state.story.quests[SPIRITWAY]
    trip.act('story_accept:'+SPIRITWAY)
    trip.travel(SHORE)
    trip.confirm_lock(LANDING,'二つ')
    targets = nodes[SHORE]['breakTargets']
    assert len(targets)==2
    for index, point in enumerate(targets):
        enemy = next(e for e in trip.state.enemies.values() if e.id==point['entity'])
        trip.approach(enemy.x-40,enemy.y,point['id'])
        trip.tick(1,trip.inputs['right'])
        before = trip.totals(),trip.state.mora
        trip.tick(42,trip.lua.table(attack=True))
        assert enemy.hp==0 and (trip.totals(),trip.state.mora)==before
        if index==0:
            trip.restore()
            if not trip.state.holdAllyFire:
                trip.act('hold_ally_fire')
            trip.travel(SHORE)
            assert trip.state.story.quests[SPIRITWAY].sweep[point['id']]
            assert not any(e.id==point['entity'] and e.hp>0 for e in trip.state.enemies.values())
            trip.confirm_lock(LANDING,'二つ')
    ride, = trip.travel(LANDING)
    assert ride['mode']=='spiritway' and trip.state.story.quests[SPIRITWAY].count==2
    return dict(devices=len(targets),partialDeviceSaveRestored=True,locks=trip.locks,outbound=ride)


def build():
    scenes = FieldBattleScenes(WORK,pose_directory='field-packed/')
    specs = {b['node']:b for b in read('content/field-boss-spawns.json')['fieldBosses']}
    rows = {}
    engine = runtime()

    def fight(trip, arena, *path):
        rows[arena] = fight_arena(trip,specs[arena],path,scenes)

    low = ready(PORT_SAVE,engine,120)
    rilai, peak = 'night-wind-rilai-clearing','atocpan-peak-cave'
    pair, bay = 'atocpan-battlegoat-ironclaw-field','zapabay-tenochtzitoc-shallows'
    fork, trail, glade = 'night-wind-seaward-fork','atocpan-peak-rock-trail','atocpan-domain-side-clearing'
    for quest in (SIGNS,SURVEY):
        assert not low.state.story.quests[quest]
        low.act('story_accept:'+quest)
    low.travel(fork)
    low.mark(SIGNS,1)
    fight(low,rilai,'nat-wp-79053',fork)
    low.mark(SIGNS,2)
    low.warp(HUB)
    low.report(SIGNS)
    low.travel(trail)
    low.mark(SURVEY,1)
    fight(low,peak,'nat-wp-82571',trail)
    assert rows[peak]['returnHeight']==346
    low.travel('sites-hunt-82577')
    low.cross(glade)
    low.mark(SURVEY,2)
    fight(low,pair,'nat-wp-82564',glade)
    low.cross('nat-wp-82564')
    low.cross(glade)
    low.warp(HUB)
    low.report(SURVEY)
    rows[rilai]['report']=low.reports[0]
    rows[pair].update(report=low.reports[1],walkedBothApproaches=True)
    low.travel('nat-wp-85972')
    fight(low,bay,'nat-wp-85972')
    assert rows[bay]['returnHeight']==419
    verify_restore(low,specs,rows,(rilai,peak,pair,bay))

    coast = ready(COAST_SAVE,engine,130)
    summit, mountain = 'sacred-mountain-east-isle-dais','nat-mountain-camp'
    coast.travel('nat-wp-82560')
    lift, = coast.travel(mountain)
    assert lift['mode']=='lift'
    coast.travel('nat-wp-84107')
    fight(coast,summit,'nat-wp-84107')
    assert rows[summit]['returnHeight']==401
    rows[summit]['mountainLift']=lift
    verify_restore(coast,specs,rows,(summit,))

    island = ready(ISLAND_SAVE,engine,180)
    bronze = 'ochka-bronzelock-island-court'
    passage = open_spiritway(island)
    fight(island,bronze,'nat-wp-80030',SHORE,LANDING)
    assert rows[bronze]['returnHeight']==410
    return_ride, = island.travel(SHORE)
    assert return_ride['mode']=='spiritway'
    island.warp(DOCK)
    island.report(SPIRITWAY)
    rows[bronze].update(passage=passage | dict(returnRide=return_ride),report=island.reports[-1])
    verify_restore(island,specs,rows,(bronze,))
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n','utf8')


if __name__ == '__main__':
    build()
