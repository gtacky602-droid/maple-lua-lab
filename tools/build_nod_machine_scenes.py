"""Capture both Nod-Krai encounters from one earned quest continuation."""

import json

from build_atocpan_boss_scenes import controls, motion
from build_spirit_duckle_scenes import open_save
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from test_earned_sumeru_baptist import completed_commissions


WORK = ROOT / 'work/nod-machines-scenes'
LOW = ROOT / 'work/spirit-duckle-scenes/knuckle-duckle-complete.json'
SOURCE = WORK / 'vault/final-flower-complete.json'
HUB, ROAD = 'nod-town', 'nod-field'
SHIP, HERRA = 'nod-battleship-depot', 'nod-herra-terrace'
SHIP_ID, HERRA_ID = 'boss-23090101', 'boss-20081001'
SHIP_CUES = {
    ('FBT01', 68): ('saw-warning', '歯車刃の薙ぎ払い・予告'),
    ('FBT01', 121): ('saw-hit', '歯車刃の薙ぎ払い'),
    ('FBT01', 176): ('saw-recovery', '歯車刃が止まる・反撃'),
    ('FBT02', 77): ('cannon-warning', '冷却砲の二連射・着弾順①と②'),
    ('FBT02', 123): ('cannon-first', '冷却砲の二連射・①着弾'),
    ('FBT02', 191): ('cannon-second', '冷却砲の二連射・②着弾'),
    ('FBT03', 73): ('plate-intact', '冷却板が開く・残り5層'),
    ('FBT03', 308): ('plate-closed', '冷却板が閉じる・放出の位置'),
    ('FBT03', 331): ('release', '冷却放出・床の印に着弾'),
    ('FBT03', 364): ('release-recovery', '冷却放出が終わる・反撃'),
}
HERRA_CUES = {
    ('FHR01', 64): ('wing-warning', '銀翼の二連薙ぎ・予告'),
    ('FHR01', 114): ('wing-first', '銀翼の二連薙ぎ・一撃目'),
    ('FHR01', 180): ('wing-second', '銀翼の二連薙ぎ・二撃目'),
    ('FHR02', 68): ('dive-warning', '飛翔からの着地・着地点の予告'),
    ('FHR02', 114): ('dive-air', '飛翔からの着地・空中'),
    ('FHR02', 137): ('dive-land', '飛翔からの着地・着弾'),
    ('FHR02', 181): ('dive-recovery', '着地後の反撃時間'),
    ('FHR03', 71): ('wave-warning', '薄闇の二連波・一波目の予告'),
    ('FHR03', 190): ('wave-first', '薄闇の二連波・一波目'),
    ('FHR03', 250): ('wave-second-warning', '薄闇の二連波・同じ床に二波目の予告'),
    ('FHR03', 278): ('wave-second', '薄闇の二連波・二波目'),
    ('FHR03', 330): ('wave-recovery', '薄闇が晴れる・反撃'),
}


def write(filename, data):
    (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')


def capture_cue(trip, capture, cues, cast):
    cue = cues.get((cast.move.id,cast.tick))
    if cue:
        capture(trip,*cue,cast.move.id,cast.tick)


def armed(actor, target, reach):
    dx = target-actor.x
    return abs(dx)<=reach and dx*actor.dir>=0 and actor.lock<=0


def fight_ship(trip, capture):
    slot = trip.state.fieldSlots[SHIP_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-102,480,SHIP)
    start, hp = trip.state.t, actor.hp
    inputs = controls(trip)
    grounded = {dx:trip.lua.table(left=dx<0,right=dx>0) for dx in (-1,0,1)}
    natural, interrupted, ready = None, None, False
    locked, before_release_hp = None, None
    layers = []
    for _ in range(7700):
        if boss.hp<=0:
            break
        cast = slot.cast
        destination, on_ground = boss.x, False
        if cast and not cast.reposition:
            move, tick = cast.move.id,cast.tick
            if not cast.broken:
                capture_cue(trip,capture,SHIP_CUES,cast)
            if move=='FBT03' and cast.left:
                m = cast.move
                if natural is None:
                    if tick==m.lock:
                        locked = (cast.left,cast.right)
                    destination = boss.x-cast.dir*116
                    on_ground = tick<m.recover
                    if tick==m.plateClose:
                        assert not cast.plate and not cast.broken
                        before_release_hp = actor.hp
                    if tick==m.recover:
                        assert (cast.left,cast.right)==locked and actor.hp==before_release_hp
                        natural = dict(lane=locked,active=list(m.active[1].values()),damage=0)
                elif cast.broken:
                    age = tick-cast.broken
                    if interrupted is None:
                        assert boss.form=='down' and layers==[5,3,2,1],(boss.form,layers)
                        capture(trip,'plate-broken','冷却板を壊し、放出を中断して転倒',move,tick)
                        interrupted = dict(tick=tick,layers=[*layers,0],fireSkill='SK21')
                    if age==m.downTicks:
                        assert boss.form=='standing'
                        capture(trip,'plate-stand','転倒から立ち上がる',move,tick)
                        ready = True
                elif cast.plate:
                    plate = cast.plate
                    direction = cast.dir
                    destination = plate.x + direction*43
                    on_ground = True
                    if cast.plateLayers not in layers:
                        layers.append(cast.plateLayers)
                        if cast.plateLayers==3:
                            capture(trip,'plate-three','炎の一撃で冷却板が5層から3層へ',move,tick)
                        if cast.plateLayers==2:
                            capture(trip,'plate-two','通常攻撃で冷却板が残り2層',move,tick)
                        if cast.plateLayers==1:
                            capture(trip,'plate-one','通常攻撃で冷却板が残り1層',move,tick)
                    if abs(plate.x-actor.x)<=64 and abs(destination-actor.x)<14:
                        if not armed(actor,plate.x,64):
                            if (plate.x-actor.x)*actor.dir<0:
                                destination = plate.x
                        elif not trip.state.macro:
                            if cast.plateLayers==5 and (actor.cd.SK21 or 0)<=0:
                                trip.act('slot1')
                            elif cast.plateLayers<5 and (actor.cd.normal or 0)<=0:
                                trip.act('normal')
        step = motion(actor,destination,14 if destination!=boss.x else 87)
        attack = ready and armed(actor,boss.x,119)
        trip.tick(1,grounded[step] if on_ground else inputs[step,attack])
        assert actor.hp>0 and trip.state.returns==0, (boss.hp,actor.hp,layers)
    assert slot.phase=='respawn' and ready and natural and interrupted,(boss.hp,natural,interrupted,layers)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                natural=natural,interrupted=interrupted)


def fight_herra(trip, capture):
    slot = trip.state.fieldSlots[HERRA_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-102,480,HERRA)
    start, hp = trip.state.t, actor.hp
    inputs = controls(trip)
    grounded = {dx:trip.lua.table(left=dx<0,right=dx>0) for dx in (-1,0,1)}
    lane, before_waves, wave_proof, landing, counter, ready = None,None,None,None,None,False
    queued_hp = None
    for _ in range(6600):
        if boss.hp<=0:
            break
        cast = slot.cast
        destination, on_ground, jump, hold_jump = boss.x, False, False, False
        if cast and not cast.reposition:
            move,tick = cast.move.id,cast.tick
            capture_cue(trip,capture,HERRA_CUES,cast)
            if move=='FHR02' and cast.left:
                if tick<145:
                    side = 1 if cast.center<cast.origin else -1
                    destination = cast.origin+side*97
                    on_ground = True
                if tick==cast.move.air[2]:
                    assert boss.x==cast.center and boss.y==480
                    landing = cast.center
            if move=='FHR03' and cast.left:
                if tick==cast.move.lock:
                    lane = (cast.left,cast.right)
                    before_waves = actor.hp
                assert lane==(cast.left,cast.right)
                if 60<=tick<199:
                    destination = cast.center
                    on_ground = True
                    jump = tick==166
                    hold_jump = 166<=tick<198
                    if tick==190:
                        assert lane[0]<actor.x<lane[1] and actor.y<480-cast.move.height*88
                if 199<=tick<286:
                    destination = cast.right+48
                    on_ground = True
                    if tick==cast.move.active[2][1]:
                        assert actor.x-10>cast.right,(actor.x,cast.right)
                if tick==cast.move.recover:
                    assert actor.hp==before_waves,(actor.hp,before_waves)
                    wave_proof = dict(lane=lane,damage=0,first='jump',second='sidestep')
                    queued_hp = boss.hp
                    ready = True
                if counter is None and ready and tick>=cast.move.recover and queued_hp and boss.hp<queued_hp:
                    counter = dict(tick=tick,damage=queued_hp-boss.hp)
        step = motion(actor,destination,14 if destination!=boss.x else 73)
        attack = ready and armed(actor,boss.x,119)
        if jump:
            assert actor.ground and lane[0]<actor.x<lane[1]
            trip.act('jump')
        trip.tick(1,grounded[step] if on_ground and not hold_jump else inputs[step,attack])
        assert actor.hp>0 and trip.state.returns==0
    assert slot.phase=='respawn' and landing and wave_proof and counter,(boss.hp,landing,wave_proof,counter)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                landing=landing,waves=wave_proof,firstCounter=counter)


def replay(trip,stage,boss,key,quest,fight,capture):
    assert trip.state.story.node==HUB
    route = [HUB,ROAD,stage]
    level = trip.state.progression.level
    completed = set(completed_commissions(trip))
    trip.act(f'story_accept:{quest}')
    assert trip.state.story.quests[quest].status=='active'
    write(f'{key}-ready.json',trip.snapshot())
    assert [HUB,*(leg['id'] for leg in trip.travel(stage))]==route
    combat = fight(trip,capture)
    trip.travel(HUB)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss]
    trip.restore()
    assert cooldown['waitTicks']>0 and trip.snapshot()['fieldBosses'][boss]==cooldown
    assert set(completed_commissions(trip))==completed|{quest}
    assert trip.state.endgame.bosses[boss].clears==1 and trip.state.returns==0
    write(f'{key}-complete.json',trip.snapshot())
    return dict(level=level,route=route,combat=combat,report=trip.reports[-1],restoredCooldown=cooldown['waitTicks'])


def build():
    scenes = FieldBattleScenes(WORK)
    geometry = {SHIP:{},HERRA:{}}

    def capture(trip,key,label,move,tick):
        arena = trip.state.story.node
        if key not in scenes.views[arena]:
            scenes.capture(trip,key,label,move,tick)
            geometry[arena][key] = verify_packed_draws(trip)

    locked = open_save(LOW)
    assert locked.state.progression.level==123
    locked.travel(ROAD)
    locked.confirm_lock(SHIP,'必要レベル 124')
    locked.confirm_lock(HERRA,'必要レベル 126')

    trip = open_save(SOURCE)
    assert trip.state.progression.level==128
    assert trip.state.story.quests['knuckle-duckle-commission'].status=='complete'
    assert trip.state.story.quests['nod-moon-vault-quest'].status=='complete'
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    assert trip.core.growthSkillCondition(trip.state,'SK21') is True
    ok,_ = trip.core.configure(trip.state,trip.lua.table_from([['SK21'],[],[],[],[],[],[],[]],recursive=True))
    assert ok
    ship = replay(trip,SHIP,SHIP_ID,'battleship','battleship-commission',fight_ship,capture)
    print(ship,flush=True)
    herra = replay(trip,HERRA,HERRA_ID,'frostnight-herra','frostnight-herra-commission',fight_herra,capture)
    print(herra,flush=True)
    assert {node:len(views) for node,views in scenes.views.items()}=={SHIP:15,HERRA:12}
    scenes.write()
    write('route.json',{SHIP:dict(route=ship['route'],saveKey='battleship'),
                        HERRA:dict(route=herra['route'],saveKey='frostnight-herra')})
    write('proof.json',dict(sourceSha256=trip.source,lockedSourceSha256=locked.source,levelGates=locked.locks,
                            ship=ship,herra=herra,packedGeometry=geometry))


if __name__ == '__main__':
    build()
