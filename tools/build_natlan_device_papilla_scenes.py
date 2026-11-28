"""Capture the Configuration Device and Mimic Papilla from earned progression."""

import json
from argparse import ArgumentParser
from pathlib import Path

from build_natlan_saurian_scenes import FIELD, HUB, QUARRY
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from runtime import runtime
from test_earned_sumeru_baptist import completed_commissions
from test_earned_survey_itineraries import SurveyJourney


WORK = ROOT / 'work/natlan-device-papilla-scenes'
SOURCE = WORK / 'sunset-complete.json'
LOCKED_SOURCE = ROOT / 'work/natlan-saurian-scenes/yumka-complete.json'
DEVICE, PAPILLA = 'config-device-field-workshop', 'papilla-field-hollow'
DEVICE_ID, PAPILLA_ID = 'boss-24090201', 'boss-22120101'
DEVICE_CUES = {
    ('FSC01', 64): ('claws-warning', '鉤爪の交差打ち・床の予告'),
    ('FSC01', 108): ('claws-first', '鉤爪の交差打ち・一撃目'),
    ('FSC01', 168): ('claws-second', '鉤爪の交差打ち・二撃目'),
    ('FSC02', 72): ('beam-warning', '照準・二連線の予告'),
    ('FSC02', 113): ('beam-first', '照準・一発目'),
    ('FSC02', 172): ('beam-second', '照準・二発目'),
    ('FSC03', 52): ('collector-rising', '集積器が出現・受付前'),
    ('FSC03', 60): ('collector-open', '球雷砲を照準・集積器の受付開始'),
    ('FSC03', 307): ('collector-closed', '集積器の受付終了・着弾前'),
    ('FSC03', 330): ('cannon-impact', '球雷砲・予告した帯に着弾'),
    ('FSC03', 360): ('cannon-recovery', '球雷砲の後に腕を下ろす・反撃'),
}
PAPILLA_CUES = {
    ('FMP01', 17): ('root-shrinks', '暗い花が縮む・変身の始まり'),
    ('FMP01', 37): ('stem-morph', '暗い花から樹影に変身'),
    ('FMP01', 72): ('stem-warning', '樹影・正面の帯を予告'),
    ('FMP01', 135): ('stem-strike', '樹影・首落とし'),
    ('FMP01', 284): ('stem-returns', '樹影から暗い花へ戻る'),
    ('FMP02', 73): ('wing-warning', '機竜影・刃翼の予告'),
    ('FMP02', 131): ('wing-first', '機竜影・翼の一撃目'),
    ('FMP02', 191): ('wing-second', '機竜影・翼の二撃目'),
    ('FMP02', 219): ('wing-recovery', '機竜影が動きを止める・反撃'),
    ('FMP03', 67): ('fungus-warning', '菌獣影・固定した着地印'),
    ('FMP03', 114): ('fungus-airborne', '菌獣影・跳躍の頂点'),
    ('FMP03', 136): ('fungus-landing', '菌獣影・着地'),
    ('FMP03', 181): ('fungus-recovery', '菌獣影が動きを止める・反撃'),
    ('FMP03', 314): ('root-return', '菌獣影が縮んで暗い花へ戻る'),
}


def write(filename, data):
    (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')


def fight(trip, boss_id, interrupt, observe):
    slot = trip.state.fieldSlots[boss_id]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-99, 480, boss_id)
    before, start, hp = trip.totals(), trip.state.t, actor.hp
    inputs = {(dx, attack): trip.lua.table(left=dx<0,right=dx>0,attack=attack,jump=True)
              for dx in (-1,0,1) for attack in (False,True)}
    events = {}
    pending = None
    ready = False
    for _ in range(7800):
        if boss.hp <= 0:
            break
        c = slot.cast
        target = boss.x
        strike = ready and (not c or c.move.kind != 'charge' or boss.form in ('recover', 'down', 'stand'))
        if c:
            move, tick = c.move.id, c.tick
            observe(trip, c, interrupt)
            if move == 'FSC03':
                if tick == 60:
                    events.setdefault('cannonBounds', [c.left,c.right])
                if interrupt and not ready and c.summon and c.openedAt and c.summon.hp>0:
                    if pending is None:
                        pending = (trip.totals(), boss.hp, trip.state.mora)
                    events.setdefault('collectorHp', set()).add(c.summon.hp)
                    distance = (c.summon.x-actor.x)*c.dir
                    facing = actor.dir==c.dir
                    short = 20 if facing else 30  # Leave room for the step used to turn toward the collector.
                    direction = -c.dir if distance<short else c.dir if distance>55 or not facing else 0
                    trip.tick(1,inputs[direction, direction==0])
                    continue
                if c.brokenAt:
                    if pending is not None:
                        assert pending == (trip.totals(), boss.hp, trip.state.mora)
                        pending = None
                    events.setdefault('interruptedAt', c.brokenAt)
                    ready |= tick-c.brokenAt >= 191
                elif not interrupt:
                    if 262<=tick<344:
                        target = c.right+36 if boss.x>=(c.left+c.right)/2 else c.left-36
                    if tick == 332:
                        events.setdefault('liveCannon', [c.left,c.right])
                    ready |= tick>=c.move.recover
            if move == 'FMP03':
                if tick == 132:
                    assert boss.x==c.dest and boss.y==480
                    events.setdefault('fixedLanding', c.dest)
                ready |= tick>=315
            if boss_id == PAPILLA_ID and actor.ground and any(
                tick==window[1]-18 for window in c.move.active.values()
            ):
                trip.act('jump')
        dx = target-actor.x
        target_move = target != boss.x
        turn = abs(dx)>7 and dx*actor.dir<0
        reach = 7 if target_move else 89
        direction = 1 if dx>reach or (turn and dx>0) else -1 if dx<-reach or (turn and dx<0) else 0
        trip.tick(1, inputs[direction, strike and abs(dx)<121 and not turn and not target_move])
        assert actor.hp>0 and trip.state.returns==before[2]
    assert slot.phase=='respawn' and trip.state.kills==before[0]+1, (boss_id,boss.hp,events)
    if interrupt:
        assert events['collectorHp']=={1,2,3} and 'interruptedAt' in events
        assert 'liveCannon' not in events and pending is None
        events['collectorHp'] = [3,2,1,0]
    elif boss_id == DEVICE_ID:
        assert events['liveCannon']==events['cannonBounds']
    else:
        assert 'fixedLanding' in events
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,events=events)


def replay(path, arena, boss_id, quest, interrupt, observe):
    trip = SurveyJourney(path,runtime(),select_traveler=True)
    old_commissions = set(completed_commissions(trip))
    assert trip.state.story.node==HUB and trip.state.story.quests[quest].status=='active'
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    level = trip.state.progression.level
    route = [leg['id'] for leg in trip.travel(arena)]
    assert route==[QUARRY,FIELD,arena]
    combat = fight(trip,boss_id,interrupt,observe)
    trip.travel(HUB)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss_id]
    trip.restore()
    assert cooldown['waitTicks']>0 and trip.snapshot()['fieldBosses'][boss_id]==cooldown
    assert set(completed_commissions(trip))==old_commissions|{quest}
    assert trip.state.endgame.bosses[boss_id].clears==1 and trip.state.returns==0
    return trip,dict(level=level,combat=combat,route=[HUB,*route],report=trip.reports[-1],
                     restoredCooldown=cooldown['waitTicks'],sourceSha256=trip.source)


def build(source, locked_source):
    scenes = FieldBattleScenes(WORK)
    geometry = {DEVICE:{},PAPILLA:{}}

    def observe(trip, c, interrupt):
        arena, move, tick = trip.state.story.node, c.move.id, c.tick
        if interrupt:
            cue = None
            if c.summon and c.openedAt:
                cue = {2:('collector-two-left','集積器に1回命中・残り2回'),
                       1:('collector-one-left','集積器に2回命中・残り1回')}.get(c.summon.hp)
            if c.brokenAt:
                cue = {1:('cannon-interrupted','球雷砲が中断・反撃'),
                       190:('device-stands','中断後に機体が浮き上がる')}.get(tick-c.brokenAt)
        else:
            cues = DEVICE_CUES if arena==DEVICE else PAPILLA_CUES
            cue = cues.get((move,tick))
        if cue and cue[0] not in scenes.views[arena]:
            scenes.capture(trip,*cue,move,tick)
            geometry[arena][cue[0]] = verify_packed_draws(trip)

    locked = SurveyJourney(locked_source,runtime(),select_traveler=True)
    assert locked.state.progression.level==104
    locked.travel(FIELD)
    locked.confirm_lock(DEVICE,'必要レベル 106')
    locked.confirm_lock(PAPILLA,'必要レベル 108')
    seed = SurveyJourney(source,runtime(),select_traveler=True)
    assert seed.state.progression.level==109 and seed.state.story.quests['natlan-sunset-duel'].status=='complete'
    assert seed.state.story.quests['yumka-commission'].status=='complete'
    seed.act('story_accept:config-device-commission')
    write('config-device-ready.json',seed.snapshot())
    ready = WORK/'config-device-ready.json'
    _,natural = replay(ready,DEVICE,DEVICE_ID,'config-device-commission',False,observe)
    trip,interrupted = replay(ready,DEVICE,DEVICE_ID,'config-device-commission',True,observe)
    write('config-device-complete.json',trip.snapshot())
    trip.act('story_accept:papilla-commission')
    write('papilla-ready.json',trip.snapshot())
    trip,papilla = replay(WORK/'papilla-ready.json',PAPILLA,PAPILLA_ID,'papilla-commission',False,observe)
    write('papilla-complete.json',trip.snapshot())
    assert {node:len(views) for node,views in scenes.views.items()} == {DEVICE:15,PAPILLA:14}
    scenes.write()
    write('route.json',{DEVICE:dict(route=natural['route'],saveKey='config-device'),
                        PAPILLA:dict(route=papilla['route'],saveKey='papilla')})
    write('proof.json',dict(sourceSha256=seed.source,lockedSourceSha256=locked.source,levelGates=locked.locks,
                            deviceNatural=natural,deviceInterrupted=interrupted,papilla=papilla,packedGeometry=geometry))
    print(natural['combat'],interrupted['combat'],papilla['combat'],flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save',type=Path,default=SOURCE)
    parser.add_argument('--locked-save',type=Path,default=LOCKED_SOURCE)
    args=parser.parse_args()
    build(args.from_save.resolve(),args.locked_save.resolve())
