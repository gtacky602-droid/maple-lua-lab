"""Capture Atocpan's two field bosses from the earned Natlan route."""

import json
from argparse import ArgumentParser
from pathlib import Path

from build_natlan_saurian_scenes import FIELD, HUB, QUARRY
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from runtime import runtime
from test_earned_sumeru_baptist import completed_commissions
from test_earned_survey_itineraries import SurveyJourney


WORK = ROOT / 'work/atocpan-boss-scenes'
SOURCE = WORK / 'iansan-complete.json'
LOCKED = ROOT / 'work/natlan-device-papilla-scenes/papilla-complete.json'
LAVA, OVERSEER = 'atocpan-lava-field', 'atocpan-overseer-ruin'
LAVA_ID, OVERSEER_ID = 'boss-26270301', 'boss-24090501'
LAVA_CUES = {
    ('FLD01', 66): ('slam-warning', '岩腕の打ち下ろし・予告'),
    ('FLD01', 112): ('slam-impact', '岩腕の打ち下ろし・着弾'),
    ('FLD01', 150): ('slam-recovery', '岩腕が下りる・反撃'),
    ('FLD02', 63): ('fissure-warning', '地割れの二連・着弾順の①と②'),
    ('FLD02', 112): ('fissure-first', '地割れの二連・①が着弾'),
    ('FLD02', 179): ('fissure-second', '地割れの二連・②が着弾'),
    ('FLD03', 66): ('lunge-warning', '熔焰の突進・進路の予告'),
    ('FLD03', 120): ('lunge-active', '熔焰の突進・移動する攻撃範囲'),
    ('FLD03', 156): ('lunge-recovery', '熔焰の突進が止まる・反撃'),
    ('FLD04', 67): ('eruption-warning', '熔岩の二連噴出・①と②の予告'),
    ('FLD04', 132): ('eruption-first', '熔岩の二連噴出・①が着弾'),
    ('FLD04', 198): ('eruption-second', '熔岩の二連噴出・②が着弾'),
    ('FLD04', 233): ('eruption-recovery', '二連噴出を終える・反撃'),
}
OVERSEER_CUES = {
    ('FOV01', 63): ('blades-warning', '水刃の三連・一撃目の予告'),
    ('FOV01', 114): ('blade-first', '水刃の三連・一撃目'),
    ('FOV01', 185): ('blade-second', '水刃の三連・二撃目'),
    ('FOV01', 257): ('blade-third', '水刃の三連・三撃目'),
    ('FOV02', 65): ('wave-warning', '滑走水刃・進路の予告'),
    ('FOV02', 110): ('wave-start', '滑走水刃・進路の手前'),
    ('FOV02', 143): ('wave-end', '滑走水刃・進路の奥'),
    ('FOV03', 65): ('purge-warning', '三連噴流・床の①②③'),
    ('FOV03', 164): ('purge-first', '三連噴流・①が噴き上がる'),
    ('FOV03', 252): ('purge-second', '三連噴流・②が噴き上がる'),
    ('FOV03', 337): ('purge-third', '三連噴流・③が噴き上がる'),
    ('FOV03', 373): ('purge-recovery', '輪が閉じる・反撃'),
}


def write(filename, data):
    (WORK / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8')


def controls(trip):
    return {(dx, attack): trip.lua.table(left=dx<0,right=dx>0,jump=True,attack=attack)
            for dx in (-1,0,1) for attack in (False,True)}


def motion(actor, target, tolerance):
    dx = target-actor.x
    turn = abs(dx)>9 and dx*actor.dir<0
    return (1 if dx>tolerance or (turn and dx>0)
            else -1 if dx<-tolerance or (turn and dx<0) else 0)


def fight_lava(trip, observe):
    slot = trip.state.fieldSlots[LAVA_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-100,480,LAVA)
    before, hp, start = trip.totals(), actor.hp, trip.state.t
    bindings = controls(trip)
    heat_seen = []
    cooling = False
    water_started = None
    for _ in range(6800):
        if boss.hp<=0:
            break
        cast = slot.cast
        cue = LAVA_CUES.get((cast.move.id,cast.tick)) if cast else None
        if cue:
            observe(trip,*cue,cast.move.id,cast.tick)
        heat = (boss.form,boss.lavaHeat)
        if heat not in heat_seen:
            heat_seen.append(heat)
            changes = {('rock',1):('heat-one','岩の姿のまま熱1'),
                       ('molten',2):('molten-start','炎2回で熔焰の龍になる'),
                       ('molten',3):('heat-three','熔焰の龍・熱3'),
                       ('overburn',4):('overburn','炎4回で過燃焼・反撃')}
            if heat in changes:
                observe(trip,*changes[heat],'heat',boss.lavaHeat)
        if boss.form=='rock' and boss.lavaHeat==0 and ('overburn',4) in heat_seen and not cooling:
            assert water_started is not None and trip.state.t-water_started<1
            cooling = True
            observe(trip,'cooled-rock','水を当てて岩の姿に戻る','cool',0)
        dx = boss.x-actor.x
        attack_ready = abs(dx)<122 and dx*actor.dir>=0
        if cast and actor.ground and any(cast.tick==w[1]-19 for w in cast.move.active.values()):
            trip.act('jump')
        if attack_ready and not trip.state.macro and actor.lock<=0 and not cooling:
            first = cast and cast.move.id=='FLD02' and cast.tick>=214 and boss.lavaHeat==0
            second = boss.lavaHeat==1
            third = cast and cast.move.id=='FLD03' and cast.tick>=157 and boss.lavaHeat==2
            fourth = cast and cast.move.id=='FLD04' and cast.tick>=235 and boss.lavaHeat==3
            if (first or second or third or fourth) and (actor.cd.SK21 or 0)<=0:
                trip.act('slot1')
            if boss.form=='overburn' and boss.overburnTicks<=142 and water_started is None:
                assert boss.overburnTicks>40
                trip.act('slot2')
                water_started = trip.state.t
        counter = cooling
        step = motion(actor,boss.x,88)
        trip.tick(1,bindings[step,counter and attack_ready])
        assert trip.state.returns==before[2] and actor.hp>0,(boss.form,boss.hp,actor.hp,heat_seen)
    assert slot.phase=='respawn' and trip.state.kills==before[0]+1
    assert heat_seen==[('rock',0),('rock',1),('molten',2),('molten',3),('overburn',4)] and cooling, (
        heat_seen,cooling,boss.hp,
    )
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,heatPath=heat_seen,
                cooledBy='SK17',completed=True)


def fight_overseer(trip, observe):
    slot = trip.state.fieldSlots[OVERSEER_ID]
    boss = slot.enemy
    trip.approach(boss.x-100,480,OVERSEER)
    before, hp, start = trip.totals(), trip.actor.hp, trip.state.t
    bindings = controls(trip)
    natural = None
    cooled = None
    cooled_before = None
    casting = False
    ready = False
    for _ in range(7200):
        if boss.hp<=0:
            break
        cast, actor = slot.cast, trip.actor
        destination = boss.x
        if cast:
            move,tick = cast.move.id,cast.tick
            cue = OVERSEER_CUES.get((move,tick))
            if cue:
                observe(trip,*cue,move,tick)
            if move=='FOV03':
                if cast.centers and tick<cast.move.recover:
                    gap_side = 1 if cast.centers[1]<boss.x else -1
                    destination = boss.x+gap_side*84
                if cast.chilled>0 and boss.form=='cooled' and cooled is None:
                    cooled = dict(tick=tick,flowAfter=cast.flow,chilledTicks=cast.chilled)
                    observe(trip,'cryo-cooled','綾華の氷攻撃で液流の蓄積が止まる',move,tick)
                if tick>=cast.move.recover and natural is None:
                    natural = list(cast.damage.values())
                elif natural and 123<=tick<202 and not casting and cast.flow>0:
                    if trip.state.active==1:
                        trip.act('swap')
                        actor = trip.actor
                    dx = boss.x-actor.x
                    if trip.state.active==2 and abs(dx)<132 and dx*actor.dir>0 and actor.lock<=0:
                        trip.act('skill2')
                        casting = True
                        cooled_before = cast.flow
                if cooled and trip.state.active==2 and trip.state.swap<=0:
                    trip.act('swap')
                    actor = trip.actor
                if cooled and tick>=cast.move.recover:
                    ready = True
                if casting and not cooled and trip.state.active==2:
                    destination = boss.x
                elif natural and 123<=tick<202 and not cooled:
                    destination = boss.x
            if actor.ground and any(tick==w[1]-19 for w in cast.move.active.values()):
                trip.act('jump')
        dx = boss.x-actor.x
        step = motion(actor,destination,14 if destination!=boss.x else 89)
        attack = ready and abs(dx)<119 and dx*actor.dir>=0 and destination==boss.x
        trip.tick(1,bindings[step,attack])
        assert trip.actor.hp>0 and trip.state.returns==before[2],(boss.hp,trip.actor.hp,casting,cooled)
    assert slot.phase=='respawn' and trip.state.kills==before[0]+1
    assert len(natural)==3 and cooled and cooled['flowAfter']==cooled_before-1
    return dict(seconds=round(trip.state.t-start,2),travelerHpBefore=hp,travelerHpAfter=trip.state.actors[1].hp,
                allyHpAfter=trip.state.actors[2].hp,uncoolDamage=natural,
                cooling=dict(cooled,flowBefore=cooled_before,skill='ayaka:skill2'))


def replay(path, arena, boss_id, quest, fight, observe):
    trip = SurveyJourney(path,runtime(),select_traveler=True)
    before = set(completed_commissions(trip))
    assert trip.state.story.node==HUB and trip.state.story.quests[quest].status=='active'
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    level = trip.state.progression.level
    route = [leg['id'] for leg in trip.travel(arena)]
    assert route==([QUARRY,FIELD,LAVA] if arena==LAVA else [QUARRY,FIELD,LAVA,OVERSEER])
    combat = fight(trip,observe)
    trip.travel(HUB)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss_id]
    trip.restore()
    assert cooldown['waitTicks']>0 and trip.snapshot()['fieldBosses'][boss_id]==cooldown
    assert set(completed_commissions(trip))==before|{quest}
    assert trip.state.endgame.bosses[boss_id].clears==1 and trip.state.returns==0
    return trip,dict(level=level,combat=combat,route=[HUB,*route],report=trip.reports[-1],
                     restoredCooldown=cooldown['waitTicks'],sourceSha256=trip.source)


def build(source, locked_source):
    scenes = FieldBattleScenes(WORK)
    geometry = {LAVA:{},OVERSEER:{}}

    def observe(trip, key, label, move, tick):
        arena = trip.state.story.node
        if key not in scenes.views[arena]:
            scenes.capture(trip,key,label,move,tick)
            geometry[arena][key] = verify_packed_draws(trip)

    locked = SurveyJourney(locked_source,runtime(),select_traveler=True)
    assert locked.state.progression.level==109
    locked.travel(FIELD)
    locked.confirm_lock(LAVA,'必要レベル 110')
    early = SurveyJourney(WORK/'mualani-complete.json',runtime(),select_traveler=True)
    assert early.state.progression.level==110
    early.travel(LAVA)
    early.confirm_lock(OVERSEER,'必要レベル 112')
    seed = SurveyJourney(source,runtime(),select_traveler=True)
    assert seed.state.progression.level==112 and seed.state.story.quests['papilla-commission'].status=='complete'
    assert all(seed.core.growthSkillCondition(seed.state,skill) is True for skill in ('SK21','SK17'))
    ok,_ = seed.core.configure(seed.state,seed.lua.table_from([['SK21'],['SK17'],[],[],[],[],[],[]],recursive=True))
    assert ok
    feather = next(item['id'] for item in seed.snapshot()['inventory']['items']
                   if item['owner']==1 and item['slot']==2)
    attack = seed.actor.atk
    seed.act(f'artifact_remove:{feather}')
    assert 0<seed.actor.atk<attack
    seed.act('story_accept:lava-dragon-commission')
    write('lava-dragon-ready.json',seed.snapshot())
    trip,lava = replay(WORK/'lava-dragon-ready.json',LAVA,LAVA_ID,'lava-dragon-commission',fight_lava,observe)
    trip.act(f'artifact_equip:{feather}')
    assert trip.actor.atk==attack
    lava['trialFeatherRemoved'] = feather
    trip.act('story_select_joined:ayaka-join')
    assert trip.state.companion=='ayaka'
    trip.act('story_accept:overseer-commission')
    write('overseer-ready.json',trip.snapshot())
    trip,overseer = replay(WORK/'overseer-ready.json',OVERSEER,OVERSEER_ID,'overseer-commission',fight_overseer,observe)
    write('overseer-complete.json',trip.snapshot())
    assert {node:len(views) for node,views in scenes.views.items()}=={LAVA:18,OVERSEER:13}
    scenes.write()
    write('route.json',{LAVA:dict(route=lava['route'],saveKey='lava-dragon'),
                        OVERSEER:dict(route=overseer['route'],saveKey='overseer')})
    write('proof.json',dict(sourceSha256=seed.source,lockedSourceSha256=locked.source,
                            earlySourceSha256=early.source,levelGates=locked.locks+early.locks,
                            lava=lava,overseer=overseer,packedGeometry=geometry))
    print(lava['combat'],overseer['combat'],flush=True)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save',type=Path,default=SOURCE)
    parser.add_argument('--locked-save',type=Path,default=LOCKED)
    args = parser.parse_args()
    build(args.from_save.resolve(),args.locked_save.resolve())
