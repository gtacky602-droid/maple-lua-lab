"""Replay the first Regisvines and Geo Hypostasis with earned regional saves."""

import json

from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_survey_itineraries import SurveyJourney

WORK = ROOT / 'work/early-field-scenes'
ENCOUNTERS = (
    ('cryo', 'boss-26020101', 'cryo-field-grove', 'mondstadt-fresh-route/lv16-save.json'),
    ('pyro', 'boss-26020201', 'pyro-field-grotto', 'liyue-fresh-route/earned-worksites-start.json'),
    ('geo', 'boss-20040301', 'geo-field-court', 'liyue-fresh-route/earned-worksite-plan.json'),
)
JUMPS = {'FC01': (59,), 'FC02': (64,), 'FC03': (61,),
         'FP01': (68,), 'FP02': (64, 101), 'FP03': (69,),
         'FG01': (79,), 'FG02': (65, 110), 'FG03': (132,)}


def wait(trip, check, inputs=None, limit=3600):
    for _ in range(limit):
        if check():
            return
        trip.tick(1, inputs)
    raise AssertionError(f'timeout in {trip.state.story.node}')


def regisvine(trip, scenes, spec, slot, kind):
    boss, hero = slot.enemy, trip.actor
    first, third = spec['moves'][0]['id'], spec['moves'][2]['id']
    trail = {}
    did_jump = trip.lua.table(jump=True)

    def at(move, tick):
        wait(trip, lambda: slot.cast and slot.cast.move.id == move and slot.cast.tick == tick)

    if kind == 'pyro':
        trip.approach(boss.x - 194, hero.y, spec['node'])
        at(first, 89)
        hp = hero.hp
        assert 155 < boss.x - hero.x < 220 and hero.ground
        trip.act('jump')
        wait(trip, lambda: slot.cast.tick == 112, did_jump)
        assert hero.y < 480 - 33 and hero.hp == hp
        scenes.capture(trip, 'low-flame', '低い火走りを跳び越える', first, 112)
        wait(trip, lambda: slot.cast.tick == 128, did_jump)
        assert hero.hp == hp
        trail['jumpDamage'] = 0
    else:
        trip.approach(boss.x - 106, hero.y, spec['node'])
        at(first, 36)
        scenes.capture(trip, 'slam-warning', '首落としの予告', first, 36)

    trip.approach(boss.x - 104, 480, spec['node'])
    # Let the first cycle play out before committing to the three nucleus strikes.
    for move in spec['moves'][1:]:
        at(move['id'], move['lock'])
        if move['id'] == third and kind == 'cryo':
            scenes.capture(trip, 'icicle-warning', '二つの氷弾の予告', third, move['lock'])
    trip.approach(boss.x - 72, 480, spec['node'])
    at(first, 0)
    held = trip.lua.table(attack=True)
    counts = [boss.coreHits]
    while counts[-1] > 0:
        previous = counts[-1]
        wait(trip, lambda: boss.coreHits < previous, held, limit=50)
        assert boss.coreHits == previous - 1
        counts.append(boss.coreHits)
    assert boss.hp > 0 and boss.down == 0 and slot.cast.move.id == first
    scenes.capture(trip, 'nucleus-broken', '核を破壊・攻撃が終わるまで待つ', first, slot.cast.tick)
    wait(trip, lambda: boss.down > 0)
    assert boss.down == 240 and not slot.cast
    scenes.capture(trip, 'stagger', '根元の核を破壊してダウン', first, None)
    hp = boss.hp
    wait(trip, lambda: boss.hp < hp, held, limit=70)
    assert boss.down > 0
    return dict(**trail, coreHits=counts, staggerTicks=240, downHit=hp-boss.hp)


def geo(trip, scenes, spec, slot):
    boss, hero = slot.enemy, trip.actor
    trip.approach(boss.x - 72, 480, spec['node'])

    def at(tick):
        wait(trip, lambda: slot.cast and slot.cast.move.id == 'FG03' and slot.cast.tick == tick)

    wait(trip, lambda: slot.cast and slot.cast.move.id == 'FG02' and slot.cast.tick == 72)
    scenes.capture(trip, 'three-bolts', '三つの石弾・1発目', 'FG02', 72)
    at(48)
    scenes.capture(trip, 'pillar-ready', '岩の柱が立つ・攻撃受付中', 'FG03', 48)
    at(132)
    hp = hero.hp
    assert hero.ground
    trip.act('jump')
    hopping = trip.lua.table(jump=True)
    wait(trip, lambda: slot.cast.tick == 150, hopping)
    assert hero.y < 480 - 39.6 and slot.cast.cracks == 0
    scenes.capture(trip, 'pillar-shock', '柱を残したときの震動', 'FG03', 150)
    wait(trip, lambda: slot.cast.tick == 162, hopping)
    assert hero.hp == hp and not slot.cast.seen[hero.id]

    at(36)
    cast = slot.cast
    counts = [cast.cracks]
    held = trip.lua.table(attack=True)
    while counts[-1] < 3:
        previous = counts[-1]
        wait(trip, lambda: cast.cracks > previous, held, limit=48)
        assert cast.cracks == previous + 1
        counts.append(cast.cracks)
    assert cast.exposure == 0 and cast.move.pillar.expose == 150 and boss.hp > 0
    # Leave the four breaking fragments visible on the first exposure frame.
    scenes.capture(trip, 'pillar-broken', '柱を破壊・核が静止', 'FG03', cast.tick)
    hp = boss.hp
    wait(trip, lambda: boss.hp < hp, held, limit=48)
    assert slot.cast.exposure < cast.move.pillar.expose
    return dict(jumpDamage=0, pillarHits=counts, exposedTicks=150, downHit=hp-boss.hp)


def finish(trip, slot, kind):
    hero, boss = trip.actor, slot.enemy
    controls = {(direction, attack): trip.lua.table(left=direction<0, right=direction>0, attack=attack, jump=True)
                for direction in (-1, 0, 1) for attack in (False, True)}
    for _ in range(240 * 60):
        if boss.hp <= 0:
            return
        assert trip.state.returns == 0 and hero.hp > 0, (trip.state.story.node, boss.hp)
        cast = slot.cast
        if kind == 'pyro':
            busy = cast and cast.tick < cast.move.recover
            if busy and cast.tick > cast.move.lock:
                target = boss.x - cast.dir * 108
            else:
                gap = 78 if boss.down > 0 else 108
                target = boss.x - gap if hero.x < boss.x else boss.x + gap
            delta = target - hero.x
            towards = (boss.x - hero.x) * hero.dir > 0
            direction = 1 if delta > 8 else -1 if delta < -8 else 0
            if direction == 0 and not towards:
                direction = 1 if hero.x < boss.x else -1
            attack = not busy and towards and abs(boss.x - hero.x) < 122
            trip.tick(1, controls[direction, attack])
            continue
        jumps = JUMPS[cast.move.id] if cast and cast.exposure is None else ()
        if jumps and hero.ground and cast.tick in jumps:
            trip.act('jump')
        distance = boss.x - hero.x
        opening = (boss.down or 0) > 0 or (cast and cast.exposure is not None)
        desired = 78 if opening else 108
        turn = hero.dir < 0
        if distance > desired + 5 or (turn and distance >= desired):
            direction = 1
        elif distance < desired - 5 or (turn and distance < desired):
            direction = -1
        else:
            direction = 0
        safe = not jumps or all(abs(cast.tick - onset) > 18 for onset in jumps)
        attack = 0 < distance < 125 and not turn and safe
        trip.tick(1, controls[direction, attack])
    raise AssertionError((trip.state.story.node, boss.hp, hero.hp))


def replay(engine, scenes, specs, encounter, *, upgrade=False):
    kind, boss, arena, source = encounter
    spec = specs[boss]
    quest = kind + '-commission'
    trip = SurveyJourney(ROOT / 'work' / source, engine)
    hub = trip.state.story.node
    prior = trip.snapshot()
    assert boss not in prior.get('endgame', {}).get('bosses', {})
    locked = None
    hunt = None
    weapon_trial = None
    if upgrade:
        assert kind == 'pyro' and trip.state.progression.level == spec['level']
        assert trip.state.story.quests[quest].status == 'active'
        cash = trip.state.mora
        trip.act('weapon_equip:traveler:SW02')
        for _ in range(5):
            trip.act('weapon_upgrade:SW02')
        assert trip.state.weapons.upgrades.SW02 == 5 and trip.actor.atk == 10
        weapon_trial = dict(id='SW02', upgrade=5, spent=cash-trip.state.mora)
        assert weapon_trial['spent'] == 1200
    elif kind == 'pyro':
        assert trip.state.progression.level == 26 and trip.guide(arena)['status'] == 'blocked'
        trip.travel('pyro-approach')
        trip.confirm_lock(arena, '28')
        locked = trip.locks[-1]
        trip.travel('liyue-field')
        before_kills = trip.state.kills
        trip.act('auto')
        while trip.state.progression.level < spec['level']:
            assert trip.state.returns == 0 and trip.state.t < 2400, (
                trip.state.returns, trip.state.t, trip.state.progression.level,
            )
            trip.tick(60)
        trip.act('auto')
        hunt = dict(kills=trip.state.kills-before_kills, level=trip.state.progression.level)
        trip.travel(hub)
    if not upgrade:
        assert quest not in prior['story']['quests']
        trip.act('story_accept:' + quest)
    assert trip.state.story.quests[quest].status == 'active'
    (scenes.work / (kind + '-ready.json')).write_text(json.dumps(trip.snapshot(), ensure_ascii=False)+'\n','utf8')
    gear = trip.snapshot().get('weapons')
    entry, atk = trip.state.progression.level, trip.actor.atk
    trip.act('hold_ally_fire')
    assert trip.state.holdAllyFire
    route = [hub, *(leg['id'] for leg in trip.travel(arena))]
    t, kills, hp = trip.state.t, trip.state.kills, trip.actor.hp
    exp, mora = trip.state.progression.killXp, trip.state.mora
    slot = trip.state.fieldSlots[boss]
    mechanics = geo(trip, scenes, spec, slot) if kind == 'geo' else regisvine(trip, scenes, spec, slot, kind)
    trip.act('hold_ally_fire')
    assert not trip.state.holdAllyFire
    finish(trip, slot, kind)
    assert trip.state.returns == 0 and trip.actor.hp > 0 and trip.state.kills == kills + 1
    assert slot.phase == 'respawn' and trip.state.story.quests[quest].count == 1
    reward = dict(xp=trip.state.progression.killXp-exp, mora=trip.state.mora-mora)
    assert reward['xp'] > 0 and reward['mora'] == spec['mora']
    battle = dict(seconds=round(trip.state.t-t, 2), hpBefore=hp, hpAfter=trip.actor.hp, **mechanics)
    trip.travel(hub)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss]
    trip.restore()
    restored = trip.snapshot()
    assert restored['fieldBosses'][boss] == cooldown and cooldown['waitTicks'] > 0
    assert trip.state.story.quests[quest].cycles == trip.state.endgame.bosses[boss].clears == 1
    assert restored.get('weapons') == gear
    assert ([i for i in restored['inventory']['items'] if i['owner']] ==
            [i for i in prior['inventory']['items'] if i['owner']])
    before = {key for key, record in prior['story']['quests'].items() if record['status'] == 'complete'}
    after = {key for key, record in restored['story']['quests'].items() if record['status'] == 'complete'}
    assert after == before | {quest}
    return dict(source=source, sourceSha256=trip.source, entryLevel=entry, entryAtk=atk, route=route,
                locked=locked, hunt=hunt, weapon=weapon_trial, battle=battle, reward=reward, report=trip.reports[-1],
                restoredCooldown=cooldown['waitTicks'], returns=trip.state.returns)


def build():
    scenes = FieldBattleScenes(WORK)
    engine = runtime()
    specs = {b['id']: b for b in read('content/field-boss-spawns.json')['fieldBosses']}
    route = {entry[2]: replay(engine, scenes, specs, entry) for entry in ENCOUNTERS}
    kind, boss, arena, _ = ENCOUNTERS[1]
    upgraded = FieldBattleScenes(WORK / 'upgraded-pyro')
    trial = replay(engine, upgraded, specs, (kind, boss, arena, 'early-field-scenes/pyro-ready.json'), upgrade=True)
    route[arena]['upgradedReplay'] = trial
    assert {node: len(views) for node, views in scenes.views.items()} == {
        'cryo-field-grove': 4, 'pyro-field-grotto': 3, 'geo-field-court': 4,
    }
    scenes.write()
    (WORK / 'route.json').write_text(json.dumps(route, ensure_ascii=False, indent=2)+'\n','utf8')
    print({node: list(views) for node, views in scenes.views.items()})


if __name__ == '__main__':
    build()
