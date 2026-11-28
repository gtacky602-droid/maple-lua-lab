"""Replay the Inazuma island bosses and an early Liyue Serpent commission."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes
from runtime import runtime
from test_earned_inazuma_island_bosses import ISLANDS, PORT, run as run_islands
from test_earned_inazuma_thunder_pyro import until
from test_earned_survey_itineraries import SurveyJourney

WORK = ROOT / 'work/island-serpent-scenes'
ISLANDS_SAVE = ROOT / 'work/thunder-pyro-scenes/pyro-complete.json'
SERPENT_SAVE = ROOT / 'work/liyue-fresh-route/earned-worksites-start.json'
SERPENT = 'boss-24010401'
ARENA = 'ruin-serpent-field-pit'
QUEST = 'ruin-serpent-commission'
ISLAND_SCENES = {
    ('FHH01', 96): ('dolphin-airborne', '海豚の滞空と着地点'),
    ('FHH01', 118): ('dolphin-landing', '海豚の着地と水しぶき'),
    ('FHH02', 116): ('ray-wave', '水翼の叩き波'),
    ('FHH03', 48): ('rain-marks', '三点の雨紋・落下する順番'),
    ('FHH03', 210): ('water-recovery', '水が引く・反撃時間'),
    ('FWL01', 102): ('ram-airborne', '低空突進前の滞空'),
    ('FWL01', 136): ('ram-travel', '低空の蛇行突進'),
    ('FWL02', 111): ('tail-sweep', '尾の一薙ぎ'),
    ('FWL03', 86): ('first-skull', '黄金首・1発目'),
    ('FWL03', 120): ('second-skull', '黄金首・2発目'),
    ('FWL03', 180): ('head-down', '頭を下げる・反撃時間'),
}


def serpent_fight(trip, scenes):
    slot = trip.state.fieldSlots[SERPENT]
    boss, hero = slot.enemy, trip.actor
    trip.approach(boss.x - 98, 480, ARENA)
    start, hp = trip.state.t, hero.hp
    controls = {(direction, attack):trip.lua.table(left=direction<0, right=direction>0, attack=attack)
                for direction in (-1, 0, 1) for attack in (False, True)}

    def at(move, tick):
        until(trip, lambda: slot.cast and slot.cast.move.id == move and slot.cast.tick == tick)
        return slot.cast

    def move_until(target, tick, *, attack=False):
        while slot.cast.tick < tick:
            dx = target - hero.x
            direction = 1 if dx>6 else -1 if dx<-6 else 0
            trip.tick(1, controls[direction, attack])

    def nearest_gap(cast):
        a, b, c = sorted(cast.landings.values())
        return min(((a+b)/2,(b+c)/2), key=lambda x:abs(x-hero.x))

    roll = at('FRS01', 48)
    scenes.capture(trip,'roll-warning','横転の一薙ぎ・床の帯',roll.move.id,roll.tick)
    move_until(roll.origin+roll.dir*202,132)
    assert hero.hp == hp
    trip.approach(boss.x - 98, 480, ARENA)

    burrow = at('FRS02', 54)
    destination = burrow.dest
    at('FRS02', 64)
    scenes.capture(trip,'dive','潜行前・出現地点が決まる',burrow.move.id,burrow.tick)
    at('FRS02', 80)
    assert boss.underground and not trip.core.canTargetEnemy(boss) and abs(hero.x-boss.x)<125
    assert trip.frame().fieldBoss.emergeX == destination
    scenes.capture(trip,'underground','潜行中・床に残る出現の印',burrow.move.id,burrow.tick)
    target_hp = boss.hp
    until(trip, lambda: (hero.cd.normal or 0)>0, limit=20, controls=controls[0, True])
    at('FRS02', 96)
    assert boss.hp == target_hp and boss.underground and burrow.dest == destination
    away = 1 if hero.x >= destination else -1
    move_until(destination+away*102,120)
    assert boss.x == destination and trip.core.canTargetEnemy(boss)
    emerged = boss.x
    scenes.capture(trip,'emerge','地表に戻る・掘り上げの予告',burrow.move.id,burrow.tick)
    at('FRS02',150)
    assert hero.hp == hp
    at('FRS02',168)
    assert trip.frame().fieldBoss.recoveryTicks == 144
    scenes.capture(trip,'head-open','地表に停止・頭に反撃',burrow.move.id,burrow.tick)

    bombs = at('FRS03',48)
    hit_points = list(bombs.landings.values())
    gap = nearest_gap(bombs)
    move_until(gap,94)
    assert min(abs(hero.x-x) for x in hit_points)>32
    scenes.capture(trip,'bomb-flight','三点の掘削弾・1発目の飛行',bombs.move.id,bombs.tick)
    impacts = []
    for tick in (108,150,192):
        at('FRS03',tick)
        frame = trip.frame().fieldBoss
        assert list(frame.bombPoints.values()) == hit_points and hero.hp == hp
        impacts.append(tick)
        if tick == 150:
            scenes.capture(trip,'second-impact','三点の掘削弾・2発目の着弾',bombs.move.id,bombs.tick)
    at('FRS03',210)
    assert hero.hp == hp
    assert trip.state.holdAllyFire
    trip.act('hold_ally_fire')
    for _ in range(120*60):
        if slot.phase == 'respawn':
            break
        assert hero.hp > 0 and trip.state.returns == 0
        cast = slot.cast
        distance = boss.x-hero.x
        reachable = not boss.underground and (not cast or cast.tick>=cast.move.recover)
        attack = reachable and abs(distance)<122 and distance*hero.dir>=0
        side = -1 if hero.x < boss.x else 1
        target = boss.x+side*94
        if cast and cast.tick>=cast.move.lock and not reachable:
            if cast.move.kind == 'roll':
                target = cast.origin - cast.dir*94
            elif cast.move.kind == 'burrow':
                target = cast.dest + (1 if hero.x>=cast.dest else -1)*102
            else:
                target = nearest_gap(cast)
        dx = target-hero.x
        direction = 1 if dx>7 else -1 if dx<-7 else 0
        if not direction and reachable and distance*hero.dir<0:
            direction = 1 if distance>0 else -1
        trip.tick(1, controls[direction,attack])
    assert slot.phase == 'respawn' and trip.state.returns == 0 and hero.hp > 0
    return dict(seconds=round(trip.state.t-start,2), hpBefore=hp, hpAfter=hero.hp,
                lockedEmergence=destination, actualEmergence=emerged,
                hiddenAttackDamage=0, firstCycleDamage=0, bombPoints=hit_points,
                bombImpacts=impacts, interveningGap=gap, headRecoveryTicks=144)


def replay_serpent(source, scenes):
    trip = SurveyJourney(source, runtime())
    hub = 'chasm-camp'
    assert trip.state.story.node == 'liyue-harbor' and trip.state.progression.level == 26
    start = trip.state.story.node
    cash = trip.state.mora
    trip.act('weapon_equip:traveler:SW02')
    for _ in range(5):
        trip.act('weapon_upgrade:SW02')
    assert trip.actor.atk == 10 and cash-trip.state.mora == 1200
    journey = [start, *(leg['id'] for leg in trip.travel(hub))]
    assert trip.state.story.quests[QUEST] is None
    trip.act('story_accept:'+QUEST)
    assert trip.state.story.quests[QUEST].status == 'active'
    initial = trip.snapshot()
    (WORK/'serpent-ready.json').write_text(json.dumps(initial,ensure_ascii=False)+'\n','utf8')
    trip.act('hold_ally_fire')
    assert trip.state.holdAllyFire
    route = [hub, *(leg['id'] for leg in trip.travel(ARENA))]
    kills = trip.state.kills
    battle = serpent_fight(trip, scenes)
    assert trip.state.kills == kills+1 and trip.state.story.quests[QUEST].count == 1
    trip.travel(hub)
    trip.report(QUEST)
    cooldown = trip.snapshot()['fieldBosses'][SERPENT]
    trip.restore()
    restored = trip.snapshot()
    assert restored['fieldBosses'][SERPENT] == cooldown and cooldown['waitTicks'] > 0
    assert trip.state.story.quests[QUEST].cycles == trip.state.endgame.bosses[SERPENT].clears == 1
    assert restored['weapons'] == initial['weapons']
    return dict(sourceSha256=trip.source, level=26, cameFrom=journey, route=route, saveKey='serpent',
                weapon={'id':'SW02','upgrade':5,'spent':1200}, battle=battle,
                report=trip.reports[-1], restoredCooldown=cooldown['waitTicks'], returns=trip.state.returns)


def build(island_source, serpent_source):
    scenes = FieldBattleScenes(WORK)

    def observe(trip, boss, cast):
        move,tick = cast.move.id,cast.tick
        cue = ISLAND_SCENES.get((move,tick))
        if cue:
            if cue[0] in ('first-skull','second-skull'):
                index = 1 if cue[0]=='first-skull' else 2
                assert index in [item.index for item in trip.frame().fieldBoss.skulls.values()]
            scenes.capture(trip,*cue,move,tick)

    islands = run_islands(island_source, observe=observe, work=WORK)
    serpent = replay_serpent(serpent_source, scenes)
    routes = {arena: {**islands['trials'][name],
                      'route':[PORT,*islands['trials'][name]['route']], 'saveKey':name}
              for name,_,_,_,arena,*_ in ISLANDS}
    routes[ARENA] = serpent
    assert {node:len(views) for node,views in scenes.views.items()} == {
        'hydro-hypostasis-field-cove':5, 'wolflord-field-ruins':6, ARENA:7,
    }
    assert islands['returns'] == 0
    scenes.write()
    for filename,data in [('island-proof.json',islands),('route.json',routes),
                          ('proof.json',{'islands':islands,'serpent':serpent})]:
        (WORK/filename).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
    print({node:list(views) for node,views in scenes.views.items()})


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--island-save', type=Path, default=ISLANDS_SAVE)
    parser.add_argument('--serpent-save', type=Path, default=SERPENT_SAVE)
    args = parser.parse_args()
    build(args.island_save.resolve(),args.serpent_save.resolve())
