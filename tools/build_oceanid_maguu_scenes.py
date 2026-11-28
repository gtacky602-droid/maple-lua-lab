"""Replay Oceanid and Maguu Kenki from the earned Liyue and Inazuma saves."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_inazuma_bosses import fight as fight_maguu
from test_earned_survey_itineraries import SurveyJourney

WORK = ROOT / 'work/oceanid-maguu-scenes'
OCEANID = ('oceanid', 'boss-20050101', 'oceanid-field-reservoir')
MAGUU = ('maguu', 'boss-25090101', 'maguu-field-dojo')
OCEANID_SOURCE = ROOT / 'work/liyue-fresh-route/ferry-ready-save.json'
MAGUU_SOURCE = ROOT / 'work/earned-inazuma-bosses/maguu-ready.json'
OCEANID_SCENES = {
    ('FO01', 102): ('boar-rush', '水猪の短突進'),
    ('FO02', 10): ('crane-transform', '水猪から水鶴に変化'),
    ('FO02', 132): ('crane-second-wave', '水鶴の水波・2発目'),
    ('FO03', 96): ('frog-airborne', '水蛙の滞空と着地点'),
    ('FO03', 114): ('frog-landing', '水蛙が着地・飛沫の範囲'),
}
MAGUU_SCENES = {
    ('FMK01', 54): ('iai-warning', '居合の予告・斬る向きが決まる'),
    ('FMK02', 84): ('first-cut', '二段斬り・1発目'),
    ('FMK02', 144): ('second-cut', '二段斬り・2発目'),
    ('FMK03', 102): ('moving-mask', '仮面が前へ進む'),
    ('FMK03', 156): ('sheathed', '仮面が消えた後の納刀'),
}


def capture(scenes, trip, cast, definitions):
    move, tick = cast.move.id, cast.tick
    cue = definitions.get((move, tick))
    if cue:
        scenes.capture(trip, *cue, move, tick)


def oceanid(trip, scenes, boss_id):
    slot = trip.state.fieldSlots[boss_id]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x - 92, 480, boss_id)
    assert trip.state.holdAllyFire
    start, hp_start = trip.state.t, actor.hp
    controls = {(dx, attack):trip.lua.table(left=dx<0, right=dx>0, attack=attack, jump=True)
                for dx in (-1, 0, 1) for attack in (False, True)}
    jumps = {'FO01': (72,), 'FO02': (68, 116), 'FO03': (94,)}
    form_seen = {}
    hit_boar = False
    hp_before_crane = None
    launch = {}
    ground_hit = None
    completed_cycle = False
    for _ in range(125 * 60):
        if boss.hp <= 0:
            break
        assert actor.hp > 0 and trip.state.returns == 0, (boss.hp, actor.hp)
        cast = slot.cast
        dx = boss.x - actor.x
        direction = 1 if dx>99 else -1 if dx<-99 else 0
        if not direction and abs(dx)>8 and dx*actor.dir<0:
            direction = 1 if dx>0 else -1
        attack = completed_cycle
        if cast:
            code, tick = cast.move.id, cast.tick
            capture(scenes, trip, cast, OCEANID_SCENES)
            if actor.ground and tick in jumps[code]:
                trip.act('jump')
            if code == 'FO01' and tick < 28 and not hit_boar:
                # One ordinary input at the first manifestation carries damage into the next.
                hit_boar = boss.hp < boss.maxhp
                attack = not hit_boar
            if code == 'FO01' and tick == 102 and hp_before_crane is None:
                assert hit_boar and 0 < boss.hp < boss.maxhp
                hp_before_crane = boss.hp
            if code == 'FO02' and tick == 10 and 'crane' not in form_seen:
                assert boss.hp == hp_before_crane and boss.form == 'crane'
                form_seen['boar'] = {'entity': boss.id, 'hp': hp_before_crane}
                form_seen['crane'] = {'entity': boss.id, 'hp': boss.hp}
            if code == 'FO02' and tick in (78, 126) and 'frog' not in form_seen:
                wave = 1 if tick == 78 else 2
                assert cast.projectiles[wave] is not None
                launch[wave] = tick
            if code == 'FO03' and tick == 96 and not completed_cycle:
                frame = trip.frame().fieldBoss
                assert frame.flying and frame.landingX == cast.dest and boss.y < 450
                form_seen['frog'] = {'entity': boss.id, 'hp':boss.hp,
                                     'airborneY':boss.y, 'landingX':frame.landingX}
                assert boss.hp == hp_before_crane
            if code == 'FO03' and tick == cast.move.recover and not completed_cycle:
                assert boss.y == 480 and '水蛙を攻撃（あと' in trip.frame().fieldBoss.label
                completed_cycle = True
                attack = True
        hp = boss.hp
        attack = attack and abs(dx)<125 and dx*actor.dir>=0
        trip.tick(1, controls[direction, attack])
        if completed_cycle and attack and ground_hit is None and boss.hp < hp:
            assert boss.y == 480
            ground_hit = hp - boss.hp
            trip.act('hold_ally_fire')
            assert not trip.state.holdAllyFire
    assert slot.phase == 'respawn' and list(form_seen) == ['boar','crane','frog']
    assert launch == {1:78, 2:126} and ground_hit, (launch, ground_hit)
    return dict(seconds=round(trip.state.t-start,2), startHP=hp_start, finishHP=actor.hp,
                forms=form_seen, waveTicks=list(launch.values()), landedHit=ground_hit)


def maguu(trip, scenes, boss_id):
    mask = {}

    def observe(journey, boss, cast):
        capture(scenes, journey, cast, MAGUU_SCENES)
        if cast.move.id != 'FMK03' or cast.tick not in (90, 102, 143, 144):
            return
        if cast.tick not in mask:
            frame = journey.frame().fieldBoss
            assert (frame.maskX is None) == (cast.tick == 144)
            mask[cast.tick] = frame.maskX

    result = fight_maguu(trip, boss_id, 'maguu', observe)
    assert set(mask) == {90, 102, 143, 144}
    assert abs(mask[143]-mask[90]) > abs(mask[102]-mask[90]) > 0
    return dict(result, maskPositions=mask)


def replay(scenes, engine, encounter, source, play):
    name, boss, arena = encounter
    trip = SurveyJourney(source, engine)
    hub = trip.state.story.node
    quest = name + '-commission'
    before = trip.snapshot()
    assert boss not in before.get('endgame', {}).get('bosses', {})
    weapon = None
    if name == 'oceanid':
        cash = trip.state.mora
        trip.act('weapon_equip:traveler:SW02')
        for _ in range(5):
            trip.act('weapon_upgrade:SW02')
        assert trip.actor.atk == 10 and cash-trip.state.mora == 1200
        weapon = dict(id='SW02', upgrade=5, spent=1200)
    if quest not in before['story']['quests']:
        trip.act('story_accept:' + quest)
    assert trip.state.story.quests[quest].status == 'active'
    ready = trip.snapshot()
    (scenes.work / (name + '-ready.json')).write_text(
        json.dumps(ready, ensure_ascii=False)+'\n', 'utf8')
    level, atk = trip.state.progression.level, trip.actor.atk
    initial = trip.state.kills, trip.state.mora, trip.state.progression.killXp
    trip.act('hold_ally_fire')
    assert trip.state.holdAllyFire
    route = [hub, *(stop['id'] for stop in trip.travel(arena))]
    battle = play(trip, scenes, boss)
    if trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    assert trip.state.returns == 0 and trip.state.kills == initial[0] + 1
    assert trip.state.story.quests[quest].count == 1
    rewards = dict(mora=trip.state.mora-initial[1], xp=trip.state.progression.killXp-initial[2])
    assert rewards['mora'] > 0 and rewards['xp'] > 0
    trip.travel(hub)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss]
    trip.restore()
    restored = trip.snapshot()
    assert cooldown['waitTicks'] > 0 and restored['fieldBosses'][boss] == cooldown
    assert trip.state.story.quests[quest].cycles == trip.state.endgame.bosses[boss].clears == 1
    assert restored.get('weapons') == ready.get('weapons')
    assert ([i for i in restored['inventory']['items'] if i['owner']] ==
            [i for i in ready['inventory']['items'] if i['owner']])
    previous = {k for k,v in ready['story']['quests'].items() if v['status'] == 'complete'}
    assert {k for k,v in restored['story']['quests'].items() if v['status'] == 'complete'} == previous | {quest}
    return dict(sourceSha256=trip.source, route=route, entryLevel=level, entryAtk=atk,
                weapon=weapon, battle=battle, rewards=rewards, report=trip.reports[-1],
                restoredCooldown=cooldown['waitTicks'], returns=trip.state.returns)


def build(oceanid_source, maguu_source):
    engine = runtime()
    scenes = FieldBattleScenes(WORK)
    cases = ((OCEANID, oceanid_source, oceanid), (MAGUU, maguu_source, maguu))
    routes = {case[2]:replay(scenes, engine, case, source, play) for case, source, play in cases}
    assert {node:len(views) for node,views in scenes.views.items()} == {OCEANID[2]:5, MAGUU[2]:5}
    scenes.write()
    (WORK / 'route.json').write_text(json.dumps(routes, ensure_ascii=False, indent=2)+'\n','utf8')
    print({node:list(views) for node,views in scenes.views.items()})


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--oceanid-save', default=OCEANID_SOURCE)
    parser.add_argument('--maguu-save', default=MAGUU_SOURCE)
    args = parser.parse_args()
    build(Path(args.oceanid_save).resolve(), Path(args.maguu_save).resolve())
