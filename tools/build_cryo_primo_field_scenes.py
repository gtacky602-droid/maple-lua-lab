"""Capture the Dragonspine and Liyue battles during earned progression."""

import json
from math import isclose

from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import native, runtime
from test_earned_survey_itineraries import SurveyJourney
from tools.build_early_field_scenes import wait


WORK = ROOT / 'work/cryo-primo-field-scenes'
CRYO = 'boss-20040501'
PRIMO = 'boss-26050101'
CASES = (
    ('cryo', CRYO, 'dragonspine-camp', 'mondstadt-fresh-route/liyue-save.json', 20),
    ('primo', PRIMO, 'liyue-harbor', 'liyue-fresh-route/earned-shortcut-lift.json', 36),
)
SCENES = {
    ('FHC01', 54): ('wheel-warning', '氷輪の直走・走路の予告'),
    ('FHC01', 125): ('wheel-travel', '氷輪の直走・突進中'),
    ('FHC02', 50): ('clap-warning', '双掌の氷挟み・床の予告'),
    ('FHC02', 94): ('clap-impact', '双掌の氷挟み・攻撃範囲'),
    ('FHC03', 48): ('fall-warning', '三本の落氷・番号順の予告'),
    ('FHC03', 146): ('fall-second', '三本の落氷・2番への着弾'),
    ('FHC03', 198): ('ice-core', '殻がほどける・低い核へ反撃'),
    ('FV01', 45): ('claw-warning', '前爪二連・前方の予告'),
    ('FV01', 86): ('claw-first', '前爪二連・1発目'),
    ('FV01', 146): ('claw-second', '前爪二連・2発目'),
    ('FV02', 50): ('tail-warning', '後方の尾払い・後ろの予告'),
    ('FV02', 100): ('tail-sweep', '後方の尾払い・攻撃範囲'),
    ('FV03', 90): ('shower-warning', '原岩の噴出・床の予告'),
    ('FV03', 135): ('shower-active', '原岩の噴出・着弾範囲'),
    ('FV03', 168): ('ordinary-recovery', '息継ぎ・反撃2秒'),
}
PRIMO_JUMPS = {'FV01': (66, 126), 'FV02': (78,), 'FV03': (112,)}


def write_json(filename, data):
    (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')


def ice_target(hero, boss, cast):
    if cast.move.kind == 'wheel':
        return cast.dest + cast.dir * 104
    if cast.move.kind == 'fall':
        left, center, right = sorted(cast.points.values())
        return min(((left + center) / 2, (center + right) / 2), key=lambda point: abs(point - hero.x))
    return boss.x + (-94 if hero.x < boss.x else 94)


def battle(trip, spec, scenes):
    state, hero = trip.state, trip.actor
    slot = state.fieldSlots[spec['id']]
    boss, arena = slot.enemy, spec['node']
    ice = spec['id'] == CRYO
    trip.approach(boss.x - 106, 480, arena)
    start, hp = state.t, hero.hp
    used, recoveries, locks = set(), set(), {}
    moves = {move['id'] for move in spec['moves']}
    controls = {(d, attack): trip.lua.table(left=d < 0, right=d > 0, jump=not ice, attack=attack)
                for d in (-1, 0, 1) for attack in (False, True)}
    pivot = None
    counter = False
    for _ in range(150 * 60):
        if slot.phase == 'respawn':
            break
        assert hero.hp > 0 and not state.returns, (arena, hero.hp, boss.hp)
        cast = slot.cast
        recovering = False
        if cast:
            move, tick = cast.move, cast.tick
            recovering = tick >= move.recover
            if tick == move.lock:
                pivot = ice_target(hero, boss, cast) if ice else None
                locks.setdefault(move.id, {'tick': tick, 'x': cast.dest,
                                           'points': list(cast.points.values()) if cast.points else [],
                                           'hp': hero.hp})
            if recovering:
                recoveries.add(move.id)
            if not ice and hero.ground and tick in PRIMO_JUMPS[move.id]:
                trip.act('jump')
            cue = SCENES.get((move.id, tick))
            if cue and cue[0] not in used:
                scenes.capture(trip, *cue, move.id, tick)
                used.add(cue[0])
            if ice and tick == 144 and move.kind == 'wheel':
                assert boss.x == cast.dest
            if ice and tick == 186 and move.kind == 'fall':
                locks[move.id].setdefault('hpAfterThreeFalls', hero.hp)
        else:
            pivot = None
        ready = recoveries == moves
        if ready and state.holdAllyFire:
            trip.act('hold_ally_fire')
        distance = boss.x - hero.x
        face = distance * hero.dir >= 0
        if ice and cast and not recovering and pivot is not None:
            offset = pivot - hero.x
            attack = False
        else:
            reach = 86 if ice else 106
            offset = distance - (reach if distance >= 0 else -reach)
            if abs(offset) <= 7 and not face:
                offset = 9 if distance > 0 else -9
            attack = ready and abs(distance) < 124 and face
        direction = (1 if offset > 0 else -1) if abs(offset) > 7 else 0
        previous = boss.hp
        trip.tick(1, controls[direction, attack])
        counter = counter or (recovering and attack and boss.hp < previous)
    assert slot.phase == 'respawn' and recoveries == moves and counter, (arena, boss.hp, recoveries)
    return dict(seconds=round(state.t-start, 2), hpBefore=hp, hpAfter=hero.hp,
                locks=locks, recoveryMoves=sorted(recoveries), counterHit=counter)


def clear(engine, scenes, spec, case):
    name, boss, hub, path, level = case
    quest, arena = spec['storyChallenge'] + '-commission', spec['node']
    trip = SurveyJourney(ROOT / 'work' / path, engine)
    origin = trip.state.story.node
    approach = [] if origin == hub else [leg['id'] for leg in trip.travel(hub)]
    assert trip.state.progression.level == level and not trip.state.inventory.sampleKit
    trip.act('story_accept:' + quest)
    assert trip.state.story.quests[quest].status == 'active'
    write_json(name + '-ready.json', trip.snapshot())
    assert not trip.state.holdAllyFire
    trip.act('hold_ally_fire')
    route = [hub, *(leg['id'] for leg in trip.travel(arena))]
    xp, mora = trip.state.progression.killXp, trip.state.mora
    result = battle(trip, spec, scenes)
    reward = dict(xp=trip.state.progression.killXp-xp, mora=trip.state.mora-mora)
    assert trip.state.story.quests[quest].count == 1 and reward['mora'] == spec['mora']
    trip.travel(hub)
    trip.report(quest)
    saved = trip.snapshot()
    trip.restore()
    cooldown = saved['fieldBosses'][boss]
    assert trip.snapshot()['fieldBosses'][boss] == cooldown and cooldown['waitTicks'] > 0
    assert trip.state.story.quests[quest].cycles == trip.state.endgame.bosses[boss].clears == 1
    return dict(entryLevel=level, cameFrom=[origin, *approach], route=route, saveKey=name, sourceSha256=trip.source,
                battle=result, reward=reward, report=trip.reports[-1], restoredCooldown=cooldown['waitTicks'])


def shield_recovery(engine, spec, scenes):
    trip = SurveyJourney(ROOT / 'work/earned-oceanid/complete.json', engine)
    hero, state = trip.actor, trip.state
    assert state.progression.level >= 96 and state.story.node == 'liyue-harbor'
    original_atk = hero.atk
    trip.act('artifact_remove:602')
    assert 200 < hero.atk < min(270, original_atk)
    slots = native(trip.core.frame(state).loadout)
    slots[0][0] = 'SK20'
    trip.core.configure(state, trip.lua.table_from(slots, recursive=True))
    assert trip.core.frame(state).loadout[1][1] == 'SK20'
    if not state.holdAllyFire:
        trip.act('hold_ally_fire')
    route = ['liyue-harbor', *(leg['id'] for leg in trip.travel(spec['node']))]
    slot = state.fieldSlots[PRIMO]
    boss = slot.enemy
    trip.approach(boss.x-105, 480, spec['node'])

    def at(tick):
        wait(trip, lambda: slot.cast and slot.cast.move.id == 'FV03' and slot.cast.tick == tick)
        return slot.cast

    plain = at(124)
    player_x, enemy_x, generation, hp = hero.x, boss.x, slot.generation, hero.hp
    at(144)
    assert not plain.guardTick and plain.total == 288 and hp-hero.hp == 22
    at(168)
    ordinary = trip.frame().fieldBoss.recoveryTicks
    guarded = at(102)
    assert plain != guarded and slot.generation == generation and boss.x == enemy_x and hero.x == player_x
    hp, boss_hp = hero.hp, boss.hp
    trip.act('slot1')
    at(131)
    shield, sequence = hero.waterShield.hp, state.seq
    at(134)
    assert guarded.guardTick == 132 and guarded.total == 348
    assert hero.hp == hp and isclose(shield-hero.waterShield.hp, 22)
    # SK20 has its own counter. The boss response only extends the recovery window.
    hits = [event.value for event in state.events.values()
            if event.seq > sequence and event.kind == 'hit' and event.actor == hero.id
            and event.target == boss.id and event.element == 'hydro']
    assert boss_hp-boss.hp == sum(hits)
    scenes.capture(trip, 'shield-impact', '原岩の噴出・盾で受けた瞬間', 'FV03', 134)
    at(168)
    extended = trip.frame().fieldBoss.recoveryTicks
    at(294)
    assert trip.frame().fieldBoss.recoveryTicks == 54
    scenes.capture(trip, 'shield-extension', '盾で受けて延びた反撃時間', 'FV03', 294)
    assert (ordinary, extended) == (120, 180)
    return dict(route=route, level=state.progression.level, element=boss.element, generation=generation,
                ordinaryTicks=ordinary, guardedTicks=extended, guardTick=guarded.guardTick,
                ordinaryDamage=22, shieldHpConsumed=22, guardedDamage=0,
                waterShieldCounterDamage=sum(hits), bossDamageFromExtension=0)


def build():
    engine = runtime()
    scenes = FieldBattleScenes(WORK)
    specs = {entry['id']: entry for entry in read('content/field-boss-spawns.json')['fieldBosses']}
    routes = {}
    for case in CASES:
        spec = specs[case[1]]
        routes[spec['node']] = clear(engine, scenes, spec, case)
        print(spec['node'], routes[spec['node']]['battle'], flush=True)
    shield = shield_recovery(engine, specs[PRIMO], scenes)
    assert len(scenes.views[specs[CRYO]['node']]) == 7
    assert len(scenes.views[specs[PRIMO]['node']]) == 10
    scenes.write()
    write_json('route.json', routes)
    write_json('proof.json', dict(trials=routes, shield=shield))
    print(shield, flush=True)


if __name__ == '__main__':
    build()
