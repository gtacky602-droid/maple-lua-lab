"""Capture the Spiritspeaker and Duckle encounters from earned campaign saves."""

import json

from build_atocpan_boss_scenes import controls, motion
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from runtime import runtime
from test_earned_sumeru_baptist import completed_commissions
from test_earned_survey_itineraries import SurveyJourney


WORK = ROOT / 'work/spirit-duckle-scenes'
SPIRIT, DUCK = 'spiritspeaker-field-grotto', 'nod-duckle-workyard'
SPIRIT_ID, DUCK_ID = 'boss-25520101', 'boss-24100101'
NATLAN, NOD = 'natlan-hub', 'nod-town'
SPIRIT_ROUTE = [NATLAN, 'natlan-quarry-road', 'natlan-field', SPIRIT]
DUCK_ROUTE = [NOD, 'nod-field', DUCK]
SPIRIT_CUES = {
    ('FSP01', 60): ('brush-warning', '霊筆の二連薙ぎ・予告'),
    ('FSP01', 110): ('brush-first', '霊筆の二連薙ぎ・一撃目'),
    ('FSP01', 179): ('brush-second', '霊筆の二連薙ぎ・二撃目'),
    ('FSP02', 64): ('ice-warning', '二つの氷色の筆跡・①と②'),
    ('FSP02', 119): ('ice-first', '氷色の筆跡・①が着弾'),
    ('FSP02', 191): ('ice-second', '氷色の筆跡・②が着弾'),
    ('FSP03', 64): ('echo-deploy', '本体の横に影が二つ現れる'),
    ('FSP03', 132): ('echo-first-tell', '①の影が筆を上げる'),
    ('FSP03', 149): ('echo-first-swing', '①の影が攻撃'),
    ('FSP03', 205): ('echo-second-tell', '②の影が筆を上げる'),
    ('FSP03', 221): ('echo-second-swing', '②の影が攻撃'),
    ('FSP03', 240): ('echo-recovery', '影が消える・本体へ反撃'),
}
DUCK_CUES = {
    ('FDK01', 61): ('punch-warning', 'ミットの二連打・予告'),
    ('FDK01', 108): ('punch-first', 'ミットの二連打・一撃目'),
    ('FDK01', 178): ('punch-second', 'ミットの二連打・二撃目'),
    ('FDK02', 65): ('stomp-warning', '跳び込みハンマー・着地点の予告'),
    ('FDK02', 110): ('stomp-air', '跳び込みハンマー・空中'),
    ('FDK02', 135): ('stomp-hit', '跳び込みハンマー・着地'),
    ('FDK03', 68): ('repair-warning', '補修メカが出る側と放電の位置'),
    ('FDK03', 76): ('repair-appear', '補修メカが二機出現'),
    ('FDK03', 135): ('repair-roll', '補修メカが本体に向かう'),
    ('FDK03', 305): ('repair-arrive', '補修メカが到着・本体のHPは回復しない'),
    ('FDK03', 348): ('discharge', '放電・床の印から退避'),
    ('FDK03', 384): ('discharge-recovery', '放電を終える・反撃'),
}


def write(filename, data):
    (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')


def open_save(path):
    return SurveyJourney(path, runtime(), select_traveler=True)


def fight_spirit(trip, capture):
    slot = trip.state.fieldSlots[SPIRIT_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-104, 480, SPIRIT)
    inputs = controls(trip)
    start, hp = trip.state.t, actor.hp
    lanes, ready = None, False
    for _ in range(5200):
        if boss.hp <= 0:
            break
        cast = slot.cast
        destination = boss.x
        if cast:
            move, tick = cast.move.id, cast.tick
            cue = SPIRIT_CUES.get((move, tick))
            if cue:
                capture(trip, *cue, move, tick)
            if move == 'FSP03':
                if cast.lanes and tick >= cast.move.deploy:
                    current = [(lane.left,lane.right) for lane in cast.lanes.values()]
                    assert lanes is None or lanes == current
                    lanes = current
                    side = 1 if lanes[0][1] < boss.x else -1
                    destination = boss.x + side * 78
                ready |= tick >= cast.move.recover
        dx = boss.x-actor.x
        attack = ready and abs(dx)<119 and dx*actor.dir>=0
        trip.tick(1, inputs[motion(actor,destination,15 if destination!=boss.x else 88),attack])
        assert actor.hp>0 and trip.state.returns==0
    assert ready and slot.phase=='respawn' and lanes
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,lockedEchoLanes=lanes)


def repair_parts(cast):
    return [dict(id=f'duckle-repair-{index}', name=f'補修メカ {index}')
            for index,unit in cast.summons.items() if unit.hp>0] if cast.summons else []


def fight_duck(trip, capture):
    slot = trip.state.fieldSlots[DUCK_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-104, 480, DUCK)
    jump_inputs = controls(trip)
    ground_inputs = {dx:trip.lua.table(left=dx<0,right=dx>0) for dx in (-1,0,1)}
    start, hp = trip.state.t, actor.hp
    wave, discharge_hp, arrived, interrupted, remaining, ready = None, None, None, None, False, False
    for _ in range(8200):
        if boss.hp <= 0:
            break
        cast = slot.cast
        destination, ground = boss.x, False
        if cast and not cast.reposition:
            move, tick = cast.move.id, cast.tick
            cue = DUCK_CUES.get((move,tick))
            if cue and not cast.broken:
                capture(trip, *cue, move, tick, trailing=repair_parts(cast))
            if move=='FDK03' and cast.repairStarts:
                ground = True
                side = cast.dir
                if arrived is None:
                    if tick==cast.move.lock:
                        wave = (cast.left,cast.right)
                        discharge_hp = boss.hp
                    if tick>=cast.move.deploy:
                        destination = boss.x-side*104
                    if tick==cast.move.expire:
                        assert not cast.summons and boss.hp==discharge_hp and wave==(cast.left,cast.right)
                        arrived = dict(tick=tick,bossHpBefore=discharge_hp,bossHpAfter=boss.hp,lane=wave)
                elif not interrupted:
                    if cast.summons:
                        living = [(i,unit) for i,unit in cast.summons.items() if unit.hp>0]
                        if cast.defeatedRepairs==1 and not remaining:
                            capture(trip,'one-repair','補修メカを一機破壊・残り一機',move,tick,trailing=repair_parts(cast))
                            remaining = True
                        if living:
                            _,unit = max(living, key=lambda pair: abs(pair[1].x-boss.x))
                            destination = unit.x + side*82
                            can_hit = 72<side*(actor.x-unit.x)<98 and actor.lock<=0
                            if can_hit and actor.dir!= -side:
                                destination = unit.x
                            elif can_hit and actor.dir== -side:
                                trip.act('normal')
                    elif cast.broken is None and tick<cast.move.deploy:
                        destination = cast.repairStarts[2] + side*82
                if cast.broken is not None:
                    age = tick-cast.broken
                    if interrupted is None:
                        assert cast.defeatedRepairs==2 and boss.form=='down' and remaining, (tick,boss.form,remaining)
                        interrupted = dict(tick=tick,defeated=cast.defeatedRepairs)
                        capture(trip,'repair-interrupted','二機を破壊・放電を中断して転倒',move,tick)
                    if age==cast.move.downTicks:
                        assert boss.form=='stand'
                        capture(trip,'repair-stand','転倒から立ち上がる',move,tick)
                        ready = True
                elif arrived and wave==(cast.left,cast.right) and tick>=cast.move.expire:
                    destination = boss.x-side*104
        dx = boss.x-actor.x
        attack = ready and abs(dx)<119 and dx*actor.dir>=0
        step = motion(actor,destination,15 if destination!=boss.x else 87)
        trip.tick(1, ground_inputs[step] if ground and not ready else jump_inputs[step,attack])
        assert actor.hp>0 and trip.state.returns==0
    assert slot.phase=='respawn' and arrived and interrupted and ready, (boss.hp,arrived,interrupted,remaining)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                arrival=arrived,interruption=interrupted)


def replay(source, level, route, boss, key, quest, fight, capture):
    trip = open_save(source)
    hub, arena = route[0], route[-1]
    assert trip.state.progression.level==level
    if trip.state.story.node!=hub:
        trip.warp(hub)
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    before = set(completed_commissions(trip))
    trip.act(f'story_accept:{quest}')
    assert trip.state.story.quests[quest].status=='active'
    write(f'{key}-ready.json',trip.snapshot())
    assert [hub,*(leg['id'] for leg in trip.travel(arena))]==route
    combat = fight(trip,capture)
    trip.travel(hub)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss]
    trip.restore()
    assert cooldown['waitTicks']>0 and trip.snapshot()['fieldBosses'][boss]==cooldown
    assert set(completed_commissions(trip))==before|{quest}
    assert trip.state.endgame.bosses[boss].clears==1 and trip.state.returns==0
    write(f'{key}-complete.json',trip.snapshot())
    return dict(level=level,route=route,sourceSha256=trip.source,combat=combat,
                report=trip.reports[-1],restoredCooldown=cooldown['waitTicks'])


def build():
    scenes = FieldBattleScenes(WORK)
    geometry = {SPIRIT:{},DUCK:{}}

    def capture(trip,key,label,move,tick,**kwargs):
        arena = trip.state.story.node
        if key not in scenes.views[arena]:
            scenes.capture(trip,key,label,move,tick,**kwargs)
            geometry[arena][key] = verify_packed_draws(trip)

    gates = []
    for source,level,route,required in [
        ('atocpan-boss-scenes/overseer-complete.json',112,SPIRIT_ROUTE,114),
        ('earned-nod-first-treasure/earned-complete.json',121,DUCK_ROUTE,122),
    ]:
        trip = open_save(ROOT/'work'/source)
        assert trip.state.progression.level==level
        trip.travel(route[-2])
        trip.confirm_lock(route[-1],f'必要レベル {required}')
        gates.extend(trip.locks)

    spirit = replay(ROOT/'work/earned-natlan-port/nod-ready-save.json',120,SPIRIT_ROUTE,
                    SPIRIT_ID,'spiritspeaker','spiritspeaker-commission',fight_spirit,capture)
    print(spirit,flush=True)
    duck = replay(ROOT/'work/earned-nod-moon-paths/verified-coast-coast-complete.json',123,DUCK_ROUTE,
                   DUCK_ID,'knuckle-duckle','knuckle-duckle-commission',fight_duck,capture)
    print(duck,flush=True)
    for key in ('echo-deploy','echo-first-tell','echo-first-swing','echo-second-tell','echo-second-swing'):
        parts = scenes.views[SPIRIT][key]['parts']
        assert [part['id'] for part in parts[:2]]==['spiritspeaker-echo-1','spiritspeaker-echo-2']
        assert all(0 < part['opacity'] < 1 for part in parts[:2]) and 'opacity' not in parts[-1]
    for key,count in [('repair-appear',2),('repair-roll',2),('one-repair',1),('repair-interrupted',0)]:
        parts = scenes.views[DUCK][key]['parts']
        assert sum(part['id'].startswith('duckle-repair-') for part in parts)==count
    assert {node:len(views) for node,views in scenes.views.items()}=={SPIRIT:12,DUCK:15}
    scenes.write()
    write('route.json',{SPIRIT:dict(route=SPIRIT_ROUTE,saveKey='spiritspeaker'),
                        DUCK:dict(route=DUCK_ROUTE,saveKey='knuckle-duckle')})
    write('proof.json',dict(levelGates=gates,spiritspeaker=spirit,duckle=duck,packedGeometry=geometry))


if __name__ == '__main__':
    build()
