"""Capture both Saurian field fights from earned Natlan progression."""

import json
from argparse import ArgumentParser
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from runtime import runtime
from test_earned_survey_itineraries import SurveyJourney
from test_earned_sumeru_baptist import completed_commissions


WORK = ROOT / 'work/natlan-saurian-scenes'
SOURCE = ROOT / 'work/earned-natlan-two-trials/high-first-complete.json'
HUB, QUARRY, FIELD = 'natlan-hub', 'natlan-quarry-road', 'natlan-field'
QUCU, YUMKA = 'qucusaur-field-cavern', 'yumka-field-ravine'
BOSSES = {QUCU: ('boss-26230301', 'qucusaur'), YUMKA: ('boss-26220301', 'yumka')}
QUCU_SCENES = {
    ('FQT01', 57): ('wing-warning', '翼爪の横薙ぎ・前方の予告'),
    ('FQT01', 102): ('wing-sweep', '翼爪の横薙ぎ・翼が届く範囲'),
    ('FQT02', 55): ('quill-warning', '炎羽の二連・射線の予告'),
    ('FQT02', 99): ('first-quill', '炎羽の二連・1発目'),
    ('FQT02', 159): ('second-quill', '炎羽の二連・2発目'),
    ('FQT03', 63): ('gold-rise', '金焔形態・離陸と二つの着地点'),
    ('FQT03', 78): ('gold-feather', '金焔形態・飛行中に羽根が出現'),
    ('FQT03', 207): ('first-dive', '金焔の降下・①へ向かう姿'),
    ('FQT03', 222): ('first-landing', '金焔の降下・①に着地'),
    ('FQT03', 282): ('second-dive', '金焔の降下・②へ向かう姿'),
    ('FQT03', 302): ('second-landing', '金焔の降下・②に着地'),
    ('FQT03', 322): ('landed-recovery', '二度の降下後に翼を休める・反撃'),
}
YUMKA_SCENES = {
    ('FYM01', 63): ('tail-warning', '重尾の一回し・足元の予告'),
    ('FYM01', 115): ('tail-sweep', '重尾の一回し・尾が届く範囲'),
    ('FYM02', 63): ('belly-warning', '山王の腹落ち・固定された着地印'),
    ('FYM02', 102): ('belly-airborne', '山王の腹落ち・滞空中'),
    ('FYM02', 123): ('belly-landing', '山王の腹落ち・着地'),
    ('FYM02', 168): ('belly-recovery', '腹落ちの後に前脚をつく・反撃'),
    ('FYM03', 64): ('fruit-order', '二果の火吐き・①と②の予告'),
    ('FYM03', 109): ('first-fruit-flight', '二果の火吐き・①の炎の実が空中を進む'),
    ('FYM03', 130): ('first-fruit-impact', '二果の火吐き・①が着弾'),
    ('FYM03', 162): ('second-fruit-flight', '二果の火吐き・②の炎の実が空中を進む'),
    ('FYM03', 185): ('second-fruit-impact', '二果の火吐き・②が着弾'),
    ('FYM03', 204): ('fruit-recovery', '二果の着弾後に前脚をつく・反撃'),
}


def write(filename, data):
    (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')


def grow_to_yumka(trip):
    quest = 'natlan-kachina-charms'
    trip.act('story_accept:' + quest)
    trip.mark(quest, 1)
    trip.cross('natlan-charm-trail')
    trip.mark(quest, 2)
    trip.fight(list(trip.state.enemies.values()), trip.totals())
    trip.mark(quest, 4)
    trip.mark(quest, 5)
    trip.cross(HUB)
    trip.approach(452, 480, quest)
    trip.act('story_collect')
    trip.act('story_charm_color:teal')
    trip.act('story_charm_pattern:row')
    trip.act('story_charm_confirm')
    trip.report(quest)
    trip.restore()
    assert trip.state.story.quests[quest].status == 'complete'
    assert trip.state.progression.level == 104
    return trip.reports[-1]


def fight(trip, arena, interrupt, observe):
    boss_id, _ = BOSSES[arena]
    slot = trip.state.fieldSlots[boss_id]
    boss, hero = slot.enemy, trip.actor
    trip.approach(boss.x - 107, 480, arena)
    before, hp, start = trip.totals(), hero.hp, trip.state.t
    input_for = {(direction, attack): trip.lua.table(left=direction<0, right=direction>0,
                attack=attack, jump=True) for direction in (-1,0,1) for attack in (False,True)}
    counter_ready = False
    events = {}
    dodge_ticks = {'FQT01': (79,), 'FQT02': (84,143), 'FQT03': (201,281),
                   'FYM01': (89,), 'FYM02': (102,), 'FYM03': (109,162)}
    for _ in range(7200):
        if boss.hp <= 0:
            break
        cast = slot.cast
        target = boss
        attack_feather = False
        if cast:
            move, tick = cast.move.id, cast.tick
            observe(trip, cast, interrupt)
            if move == 'FQT03':
                if cast.summon and interrupt:
                    target, attack_feather = cast.summon, True
                    if 'interrupted' not in events:
                        events.setdefault('beforeFeather', (boss.hp, *trip.totals(), trip.state.mora))
                if cast.breakAt and 'interrupted' not in events:
                    assert events.pop('beforeFeather') == (boss.hp, *trip.totals(), trip.state.mora)
                    assert not cast.summon
                    events['interrupted'] = cast.breakAt
                if not cast.breakAt and tick in (220,300):
                    assert boss.y == 480 and boss.x == (cast.first if tick==220 else cast.second)
                    events[f'landing{tick}'] = boss.x
                counter_ready |= boss.form == 'recover'
            if move == 'FYM02' and tick == 120:
                assert boss.x == cast.dest and boss.y == 480
                events.setdefault('bellyLandingX', boss.x)
            if move == 'FYM03':
                if tick == cast.move.lock:
                    events.setdefault('fruitCenters', list(cast.points.values()))
                counter_ready |= tick >= cast.move.recover
            if tick in dodge_ticks[move] and hero.ground:
                trip.act('jump')
        dx = target.x - hero.x
        turn = abs(dx) > 7 and dx*hero.dir < 0
        reach = 59 if attack_feather else 90
        direction = 1 if dx>reach or (turn and dx>0) else -1 if dx<-reach or (turn and dx<0) else 0
        attack = (attack_feather or (counter_ready and boss.form in ('recover','resting'))) and abs(dx)<119 and not turn
        trip.tick(1, input_for[direction, attack])
        assert hero.hp > 0 and trip.state.returns == before[2], (arena, boss.hp, hero.hp)
    assert slot.phase == 'respawn' and trip.state.kills == before[0]+1
    assert 'beforeFeather' not in events
    if arena == QUCU:
        assert ('interrupted' in events) == interrupt
        assert ('landing220' in events and 'landing300' in events) == (not interrupt)
    else:
        assert abs(events['fruitCenters'][0] - events['fruitCenters'][1]) == 88
        assert 'bellyLandingX' in events
    return dict(seconds=round(trip.state.t-start,2), hpBefore=hp, hpAfter=hero.hp, events=events)


def replay(path, arena, interrupt, observe):
    boss_id, key = BOSSES[arena]
    quest = key + '-commission'
    trip = SurveyJourney(path, runtime(), select_traveler=True)
    previous = completed_commissions(trip)
    assert trip.state.story.node == HUB and trip.state.story.quests[quest].status == 'active'
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    level = trip.state.progression.level
    route = [leg['id'] for leg in trip.travel(arena)]
    assert route == [QUARRY, FIELD, arena]
    combat = fight(trip, arena, interrupt, observe)
    trip.travel(HUB)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss_id]
    trip.restore()
    assert cooldown['waitTicks'] > 0 and trip.snapshot()['fieldBosses'][boss_id] == cooldown
    assert set(completed_commissions(trip)) == {*previous, quest}
    assert trip.state.endgame.bosses[boss_id].clears == 1 and trip.state.returns == 0
    return trip, dict(level=level, combat=combat, route=[HUB,*route], report=trip.reports[-1],
                      restoredCooldown=cooldown['waitTicks'], sourceSha256=trip.source)


def build(source):
    scenes = FieldBattleScenes(WORK)
    geometry = {QUCU: {}, YUMKA: {}}

    def observe(trip, cast, interrupt):
        arena, move, tick = trip.state.story.node, cast.move.id, cast.tick
        if arena == QUCU and interrupt:
            age = tick-cast.breakAt if cast.breakAt else -1
            cue = {4: ('feather-fall', '羽根が砕ける・クク竜が落下'),
                   24: ('feather-recovery', '二度の降下を取り消し・地上で反撃')}.get(age)
        else:
            cues = QUCU_SCENES if arena == QUCU else YUMKA_SCENES
            cue = cues.get((move,tick))
        if cue and cue[0] not in scenes.views[arena]:
            scenes.capture(trip, *cue, move, tick, summon=cast.summon)
            geometry[arena][cue[0]] = verify_packed_draws(trip)

    seed = SurveyJourney(source, runtime(), select_traveler=True)
    assert seed.state.progression.level == 103 and seed.state.story.quests['natlan-two-trials'].status == 'complete'
    seed.travel(FIELD)
    seed.confirm_lock(YUMKA, '必要レベル 104')
    seed.travel(HUB)
    seed.act('story_accept:qucusaur-commission')
    write('qucusaur-ready.json', seed.snapshot())
    _, natural = replay(WORK/'qucusaur-ready.json', QUCU, False, observe)
    trip, interrupted = replay(WORK/'qucusaur-ready.json', QUCU, True, observe)
    kachina = grow_to_yumka(trip)
    write('qucusaur-complete.json',trip.snapshot())
    trip.act('story_accept:yumka-commission')
    write('yumka-ready.json',trip.snapshot())
    trip, yumka = replay(WORK/'yumka-ready.json', YUMKA, False, observe)
    write('yumka-complete.json',trip.snapshot())
    assert {node:len(views) for node,views in scenes.views.items()} == {QUCU:14, YUMKA:12}
    scenes.write()
    write('route.json', {QUCU:dict(route=natural['route'],saveKey='qucusaur'),
                         YUMKA:dict(route=yumka['route'],saveKey='yumka')})
    write('proof.json', dict(sourceSha256=seed.source, levelGate=seed.locks, natural=natural,
                            interrupted=interrupted,kachina=kachina,yumka=yumka,packedGeometry=geometry))
    print(natural['combat'], interrupted['combat'], yumka['combat'], flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save',type=Path,default=SOURCE)
    build(parser.parse_args().from_save.resolve())
