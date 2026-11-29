"""Capture both early field fights from earned checkpoints on the standard profiles."""

import json

from field_battle_scenes import FieldBattleScenes, ROOT, verify_packed_draws
from runtime import runtime
from test_earned_branch_quests import Journey
from test_earned_snezhnaya_bosses import Encounter, Trial


WORK = ROOT / 'work/suanni-vigil-atlas-scenes'
SUANNI = Encounter('boss-26190101', 'suanni-field-sanctum', 'suanni-commission', 'chenyu-camp')
VIGIL = Encounter('boss-24111101', 'windrest-vigil-court', 'fallen-vigil-commission', 'dornman-camp')
SUANNI_SOURCE = ROOT / 'work/liyue-fresh-route/earned-worksite-plan.json'
VIGIL_SOURCE = ROOT / 'work/mondstadt-fresh-route/lv18-save.json'
SUANNI_CUES = {
    'FSU01': {
        51: ('claw-warning', '前爪・風尾の二つの予告'),
        99: ('claw', '正面への前爪'),
        137: ('tail-warning', '後方への風尾の予告'),
        171: ('tail', '後方への風尾'),
        214: ('claw-recover', '前爪と風尾を終える・反撃'),
    },
    'FSU02': {
        52: ('blades-warning', '双水刃・一射目の予告'),
        103: ('blades-first', '進む一射目の水刃'),
        146: ('blades-next', '双水刃・二射目の予告'),
        163: ('blades-second', '進む二射目の水刃'),
        226: ('blades-recover', '双水刃を終える・反撃'),
    },
    'FSU03': {
        65: ('fall-warning', '① 風環と② 着地点を予告'),
        111: ('fall-wind', '① 風環が発生'),
        133: ('fall-destination', '② 青い着地点が残る'),
        159: ('fall-lift', '飛泉落とし・飛び上がる'),
        174: ('fall-air', '着地点へ飛翔'),
        195: ('fall-land', '② 予告の位置に着地'),
        212: ('fall-wave', '着地点の前に水波が流れる'),
        234: ('fall-recover', '頭を下げる・反撃'),
    },
}
VIGIL_CUES = {
    'FV01': {
        53: ('lunge-warning', '金槍の二連突進・床の予告'),
        108: ('lunge-first', '金槍の一撃目'),
        148: ('lunge-next', '金槍の二撃目の予告'),
        179: ('lunge-second', '金槍の二撃目'),
        220: ('lunge-recover', '突進を終える・反撃'),
    },
    'FV02': {
        59: ('spear-warning', '槍落とし・位置を固定'),
        98: ('spear-drop', '固定した位置に槍が降る'),
        113: ('spear-impact', '槍が着弾・本体は空中に残る'),
        160: ('spear-flight', '本体が予告位置へ移動'),
        181: ('spear-landing', '本体が地面に着く'),
        225: ('spear-recover', '降下を終える・反撃'),
    },
    'FV03': {
        65: ('stars-monitor-first', '元素監視①'),
        145: ('stars-monitor-second', '元素監視②'),
        225: ('stars-placed', '二つの元素星が残り2層で出現'),
        273: ('stars-warning', '元素星①の放光予告'),
        291: ('stars-first', '元素星①の放光'),
        341: ('stars-next', '元素星②の放光予告'),
        363: ('stars-second', '元素星②の放光'),
        420: ('stars-recover', '星が消えて本体に反撃'),
    },
}


def write(name, data):
    (WORK / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def enter(spec, source, key, engine):
    journey = Journey(source, engine=engine)
    approach = [leg['id'] for leg in journey.travel(spec.hub)]
    write(key + '-ready.json', journey.snapshot())
    trial = Trial(spec, False, file=WORK / (key + '-ready.json'), engine=engine, skills=('SK01', 'SK02'))
    assert trial.boss.hp == trial.boss.maxhp
    endgame = trial.trip.state.endgame
    assert endgame is None or not endgame.bosses[spec.id]
    return trial, dict(level=trial.trip.state.progression.level,
                       sourceSha256=journey.source, approach=approach)


def observe(trial, cues, capture):
    wanted = {(move, tick) for move, schedule in cues.items() for tick in schedule}
    for _ in range(3300):
        trial.step()
        cast = trial.slot.cast
        if not cast or cast.reposition:
            continue
        move, tick = cast.move.id, cast.tick
        if (move, tick) in wanted:
            capture(trial, *cues[move][tick], move, tick)
            wanted.remove((move, tick))
            if not wanted:
                return
    raise AssertionError((trial.diagnose(), sorted(wanted)))


def break_stars(trial, capture):
    trip, slot = trial.trip, trial.slot
    trial.until(lambda: slot.cast and slot.cast.move.id == 'FV03' and slot.cast.tick == 64, ticks=1900)
    cast = slot.cast
    direction = cast.dir
    trip.act('swap')
    assert trip.state.active == 2
    trip.approach(trial.boss.x + direction * 64, 480, 'element monitoring')
    trip.tick(1, trial.controls[-direction, False])
    assert trip.actor.dir == -direction and cast.tick < 107, trial.diagnose()
    trip.act('skill1')
    trial.until(lambda: cast.records[1] == 'pyro', ticks=52)
    capture(trial, 'stars-recorded', '元素監視①にアンバーの炎を記録', 'FV03', cast.tick)
    trial.until(lambda: trip.state.swap <= 0, ticks=60)
    trip.act('swap')
    assert trip.state.active == 1
    near = cast.origin + direction * cast.move.stars[1].offset * 88
    trip.approach(near - direction * 70, 480, 'near star')
    assert cast.tick < 216, trial.diagnose()
    trip.tick(1, trial.controls[direction, False])
    trip.tick(216 - cast.tick)
    assert cast.starDevices
    assert [star.element for star in cast.starDevices.values()] == ['pyro', 'none']
    capture(trial, 'stars-colored', '炎を記録した星と未記録の星', 'FV03', cast.tick)
    hp = trial.boss.hp
    layers = [2, 2]
    captured_contact = False
    for _ in range(180):
        target = next((star for star in cast.starDevices.values() if star.layers>0), None) if cast.starDevices else None
        if not target:
            break
        # Work outward from behind the near star, facing along the two stars.
        dx = (target.x - trip.actor.x) * direction
        travel = direction if dx > 82 or trip.actor.dir != direction else -direction if dx < 55 else 0
        trip.tick(1, trial.controls[travel, 0 < dx < 108 and trip.actor.dir == direction])
        new = [star.layers for star in cast.starDevices.values()] if cast.starDevices else [0, 0]
        if new != layers and not captured_contact:
            capture(trial, 'star-strike', '通常攻撃で元素星の層を削る', 'FV03', cast.tick)
            captured_contact = True
        layers = new
    assert captured_contact and trial.boss.form == 'down' and cast.broken <= 396 and not cast.starDevices, trial.diagnose()
    capture(trial, 'stars-down', '両方の星を破壊・本体がダウン', 'FV03', cast.tick)
    trial.until(lambda: trial.boss.form == 'standing', ticks=205)
    capture(trial, 'stars-rise', 'ダウンから起き上がる', 'FV03', cast.tick)
    return dict(recordedElements=['pyro', 'none'], downAt=cast.broken, hpBefore=hp, hpAfter=trial.boss.hp)


def finish(trial, key):
    result = trial.finish(normal=True, ticks=8500)
    snapshot = trial.trip.snapshot()
    assert snapshot['endgame']['bosses'][trial.spec.id]['clears'] == 1
    assert 0 < snapshot['fieldBosses'][trial.spec.id]['waitTicks'] < 3600
    write(key + '-complete.json', snapshot)
    return result | dict(waitTicks=snapshot['fieldBosses'][trial.spec.id]['waitTicks'])


def clear_vigil(trial):
    """Fight through the Lv18 commission without standing in the locked spear lanes."""
    trip = trial.trip
    inputs = {
        (move, attack): trip.lua.table(left=move == -1, right=move == 1, attack=attack, jump=True)
        for move in (-1, 0, 1) for attack in (False, True)
    }
    for _ in range(8500):
        if trial.slot.phase == 'respawn':
            return
        cast, actor = trial.slot.cast, trip.actor
        if cast and cast.move.id not in trial.moves:
            trial.moves.append(cast.move.id)
        if cast and actor.ground and any(w[1]-22<=cast.tick<=w[1]-16 for w in cast.move.active.values()):
            trip.act('jump')
        dx = trial.boss.x - actor.x
        turning = abs(dx) > 8 and dx * actor.dir < 0
        direction = 1 if dx > 82 or (turning and dx > 0) else -1 if dx < -82 or turning else 0
        trip.tick(1, inputs[direction, abs(dx) < 116 and not turning])
        assert trip.state.returns == trial.returns, trial.diagnose()
    raise AssertionError(trial.diagnose())


def main():
    scenes = FieldBattleScenes(WORK)
    packed, proof, routes = {}, {}, {}
    engine = runtime()
    for spec, source, key, cues in (
        (SUANNI, SUANNI_SOURCE, 'suanni', SUANNI_CUES),
        (VIGIL, VIGIL_SOURCE, 'vigil', VIGIL_CUES),
    ):
        trial, entry = enter(spec, source, key, engine)
        trip = trial.trip
        if not trip.state.holdAllyFire:
            trip.act('hold_ally_fire')
        route = [spec.hub, *trial.paths]
        routes[spec.arena] = dict(route=route, saveKey=key)
        packed[spec.arena] = {}

        def capture(current, cue, label, move, tick):
            assert not current.trip.frame().fieldBoss.draftMoves
            scenes.capture(current.trip, cue, label, move, tick)
            packed[spec.arena][cue] = verify_packed_draws(current.trip)

        observe(trial, cues, capture)
        entry['capturedMoves'] = trial.moves.copy()
        if spec == VIGIL:
            entry['interruption'] = break_stars(trial, capture)
            trial = Trial(spec, False, file=WORK/'vigil-ready.json', engine=engine, skills=('SK01', 'SK02'))
            clear_vigil(trial)
        else:
            assert scenes.views[spec.arena]['fall-air']['parts'][0]['hover'] > 65
            trip.act('hold_ally_fire')
        proof[key] = entry | finish(trial, key)
        print(key, entry['level'], len(scenes.views[spec.arena]), proof[key]['elapsedSeconds'], flush=True)

    scenes.write()
    write('route.json', routes)
    write('proof.json', dict(battles=proof, packedGeometry=packed))


if __name__ == '__main__':
    main()
