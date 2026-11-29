"""Replay the three Snezhnaya field commissions and record their live atlas art."""

import json

from build_spirit_duckle_scenes import open_save
from build_atocpan_boss_scenes import motion
from build_nod_machine_scenes import armed
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws


WORK = ROOT/'work/snez-boss-scenes'
SOURCE = ROOT/'work/earned-white-pass-ticket/ticket-reported.json'
LOCKED = ROOT/'work/earned-nod-snow-border/snow-town-save.json'
HUB, ROAD, CUT = 'snezhnaya-hub', 'snezhnaya-field', 'white-pass-cut'
LIFE, LION, SNOW = 'immortal-construct-root-hollow','flugel-tundra-basin','drifting-snow-court'
LIFE_ID, LION_ID, SNOW_ID = 'boss-25140101','boss-26310501','boss-25135202'
LIFE_CUES = {
    ('IC01',61): ('rake-warning','根爪の二連掻き・予告'),
    ('IC01',110): ('rake-first','根爪の二連掻き・一撃目'),
    ('IC01',181): ('rake-second','根爪の二連掻き・二撃目'),
    ('IC02',112): ('seed-first-ready','赤葉の種・一粒目が飛ぶ'),
    ('IC02',135): ('seed-first','赤葉の種・一粒目が着弾'),
    ('IC02',214): ('seed-second','赤葉の種・二粒目が着弾'),
    ('IC03',68): ('bloom-glow','花が光る・開花の予告'),
    ('IC03',126): ('bloom-open','開花を中断できる・残り3打'),
    ('IC03',150): ('bloom-first','開花前の一波目'),
    ('IC03',234): ('bloom-second','開花前の二波目'),
    ('IC03',276): ('bloom-chant','灼焔の華をためる'),
    ('IC03',332): ('bloom-burst','灼焔の華・予告範囲に着弾'),
    ('IC03',366): ('bloom-recover','開花を終える・反撃'),
}
LION_CUES = {
    ('FL01',59): ('blade-ready','結晶刃の二連薙ぎ・予告'),
    ('FL01',110): ('blade-first','結晶刃の二連薙ぎ・一撃目'),
    ('FL01',181): ('blade-second','結晶刃の二連薙ぎ・二撃目'),
    ('FL02',66): ('dive-ready','翼刃の跳び込み・着地点の予告'),
    ('FL02',106): ('dive-air','翼刃の跳び込み・空中'),
    ('FL02',131): ('dive-land','翼刃の跳び込み・着地'),
    ('FL02',203): ('dive-follow','同じ場所に追撃'),
    ('FL03',70): ('thunder-ready','招雷・床の予告'),
    ('FL03',138): ('thunder','招雷が落ちる'),
    ('FL03',198): ('orb-open','風球が現れる・残り2打'),
    ('FL03',332): ('orb-absorbed','風球が本体へ吸い込まれる'),
    ('FL03',356): ('wind-sweep','使風・床の予告範囲を攻撃'),
    ('FL03',390): ('wind-recover','使風を終える・反撃'),
}
SNOW_CUES = {
    ('FDS01',59): ('slash-ready','氷剣の二連薙ぎ・予告'),
    ('FDS01',110): ('slash-first','氷剣の二連薙ぎ・一撃目'),
    ('FDS01',180): ('slash-second','氷剣の二連薙ぎ・二撃目'),
    ('FDS02',66): ('swords-ready','二条の氷剣・床の予告'),
    ('FDS02',113): ('sword-flight','一条目の氷剣が飛ぶ'),
    ('FDS02',135): ('sword-first','一条目の氷剣が着弾'),
    ('FDS02',214): ('sword-second','二条目の氷剣が着弾'),
    ('FDS03',62): ('coffin-open','氷の棺が開く・残り3打'),
    ('FDS03',151): ('coffin-wave-first','氷の棺から一波目'),
    ('FDS03',234): ('coffin-wave-second','氷の棺から二波目'),
    ('FDS03',317): ('coffin-sword-flight','棺が閉じたあとに氷剣が飛ぶ'),
    ('FDS03',337): ('coffin-sword-hit','棺を破壊できなかった場合の氷剣'),
    ('FDS03',372): ('coffin-recover','氷剣の返しを終える・反撃'),
}
ORB = (dict(id='flugel-relay-orb',name='風球'),)


def write(path,data):
    (WORK/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def controls(trip):
    return {(step,attack):trip.lua.table(left=step<0,right=step>0,attack=attack)
            for step in (-1,0,1) for attack in (False,True)}


def tap(trip, actor, target, inputs, *, attack=False, tolerance=14):
    go = motion(actor,target,tolerance)
    blow = attack and armed(actor,target,120)
    trip.tick(1,inputs[go,blow])


def read_cue(trip,observe,cues,cast,**kwargs):
    cue = cues.get((cast.move.id,cast.tick))
    if cue:
        observe(trip,*cue,cast.move.id,cast.tick,**kwargs)


def fight_life(trip,observe):
    slot = trip.state.fieldSlots[LIFE_ID]
    boss,actor = slot.enemy,trip.actor
    trip.approach(boss.x-104,480,LIFE)
    start,hp = trip.state.t,actor.hp
    inputs = controls(trip)
    natural,interrupted = None,None
    seen = []
    for _ in range(8200):
        if boss.hp<=0:
            break
        cast = slot.cast
        target,attack,tolerance = boss.x,interrupted is not None,83
        if cast and not cast.reposition:
            m,t = cast.move,cast.tick
            if not cast.broken:
                read_cue(trip,observe,LIFE_CUES,cast)
            if m.id=='IC03' and cast.waves:
                if natural is None:
                    target,tolerance = cast.origin-cast.dir*106,13
                    if t==m.lock:
                        hp_at_lock = actor.hp
                    if t==m.recover:
                        assert actor.hp==hp_at_lock
                        natural = dict(waves=[list(window.values()) for window in m.active.values()],
                                       damage=0)
                elif cast.broken and interrupted is None:
                    assert seen==[3,2,1] and boss.form=='recover',seen
                    interrupted = dict(tick=t,remaining=[*seen,0])
                    observe(trip,'bloom-interrupted','本体へ3打を当て、開花を中断',m.id,t)
                elif interrupted is None and m.counterOpen<=t<m.counterClose:
                    n = cast.bloomRemaining
                    if n not in seen:
                        seen.append(n)
                        if n in (1,2):
                            observe(trip,f'bloom-hits-{n}',f'開花を中断できる・残り{n}打',m.id,t)
                    attack = True
            elif natural is None and t>=m.lock and t<m.recover:
                target,tolerance = cast.origin-cast.dir*106,13
        tap(trip,actor,target,inputs,attack=attack,tolerance=tolerance)
        assert actor.hp>0 and trip.state.returns==0,(actor.hp,boss.hp,natural,interrupted)
    assert natural and interrupted and slot.phase=='respawn',(boss.hp,natural,interrupted,seen)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,natural=natural,interruption=interrupted)


def fight_lion(trip,observe):
    slot = trip.state.fieldSlots[LION_ID]
    boss,actor = slot.enemy,trip.actor
    trip.approach(boss.x-104,480,LION)
    start,hp = trip.state.t,actor.hp
    inputs = controls(trip)
    natural,interrupted,landing = None,None,None
    layers = []
    for _ in range(8400):
        if boss.hp<=0:
            break
        cast = slot.cast
        target,attack,tolerance = boss.x,interrupted is not None,83
        if cast and not cast.reposition:
            m,t = cast.move,cast.tick
            if not cast.broken:
                read_cue(trip,observe,LION_CUES,cast,trailing=ORB if cast.relayOrb else ())
            if m.id=='FL02' and cast.center and t==m.air[2]:
                assert boss.x==cast.center and boss.y==480
                landing = cast.center
            if m.id=='FL03' and cast.waves:
                if natural is None:
                    target,tolerance = cast.origin-cast.dir*111,13
                    if t==m.lock:
                        hp_at_lock = actor.hp
                    if t==m.recover:
                        assert actor.hp==hp_at_lock and cast.absorbedFrom and not cast.relayOrb
                        natural = dict(damage=0,absorbedAt=m.orbClose,
                                       elements=[wave.element for wave in cast.waves.values()])
                elif cast.broken and interrupted is None:
                    assert layers==[2,1] and boss.hp==before_orb_hp and boss.form=='recover',(layers,boss.hp)
                    interrupted = dict(tick=t,layers=[*layers,0],hp=boss.hp)
                    observe(trip,'orb-interrupted','風球に2打を当て、使風を中断',m.id,t)
                elif cast.relayOrb and interrupted is None:
                    orb = cast.relayOrb
                    if orb.layers not in layers:
                        layers.append(orb.layers)
                        if orb.layers==2:
                            before_orb_hp = boss.hp
                        elif orb.layers==1:
                            observe(trip,'orb-one-hit','風球・残り1打',m.id,t,trailing=ORB)
                    facing = actor.dir==-cast.dir
                    sep = cast.dir*(actor.x-orb.x)
                    target,tolerance = orb.x+cast.dir*84,12
                    if (52 if facing else 60)<=sep<=108:
                        target = actor.x if facing else orb.x
                        if armed(actor,orb.x,115):
                            trip.act('normal')
                elif t<m.recover:
                    target,tolerance = cast.origin-cast.dir*107,14
            elif natural is None and t>=m.lock and t<m.recover:
                side = cast.dir if not cast.center else (1 if cast.center>cast.origin else -1)
                target,tolerance = cast.origin-side*109,13
        tap(trip,actor,target,inputs,attack=attack,tolerance=tolerance)
        assert actor.hp>0 and trip.state.returns==0,(actor.hp,boss.hp,natural,interrupted)
    assert natural and interrupted and landing and slot.phase=='respawn',(boss.hp,natural,interrupted,landing)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                natural=natural,interruption=interrupted,landing=landing)


def fight_snow(trip,observe,*,interrupt):
    slot = trip.state.fieldSlots[SNOW_ID]
    boss,actor = slot.enemy,trip.actor
    trip.approach(boss.x-106,480,SNOW)
    start,hp = trip.state.t,actor.hp
    inputs = controls(trip)
    basic,remaining = set(),[]
    result = None
    for _ in range(8000):
        if boss.hp<=0:
            break
        cast = slot.cast
        target,tolerance,attack = boss.x,83,result is not None
        if cast and not cast.reposition:
            m,t = cast.move,cast.tick
            if m.id!='FDS03':
                if t==m.recover:
                    basic.add(m.id)
                if len(basic)<2 and m.lock<=t<m.recover:
                    target,tolerance = cast.origin-cast.dir*108,13
                attack = len(basic)==2 and (result is not None or not boss.coffinUsed)
            elif cast.lanes:
                if t==m.deploy:
                    assert boss.coffinUsed and 0<boss.hp<=660
                    saved = trip.snapshot()['fieldBosses'][SNOW_ID]
                    assert saved['flags']['coffinUsed'] is True and saved['hp']==boss.hp
                    trigger_hp,before_hp = boss.hp,actor.hp
                if not interrupt:
                    target,tolerance = cast.origin-cast.dir*110,13
                    if t==m.recover+6:
                        read_cue(trip,observe,SNOW_CUES,cast)
                        assert actor.hp==before_hp and boss.hp==trigger_hp
                        return dict(triggerHp=trigger_hp,flagSaved=True,damage=0,releaseTick=m.active[3][1])
                elif cast.broken and result is None:
                    assert remaining==[3,2,1] and boss.form=='recover',remaining
                    result = dict(triggerHp=trigger_hp,flagSaved=True,tick=t,remaining=[*remaining,0])
                    observe(trip,'coffin-interrupted','氷の棺を3打で中断・反撃',m.id,t)
                elif m.deploy<=t<m.deadline and result is None:
                    n=cast.coffinRemaining
                    if n not in remaining:
                        remaining.append(n)
                        if n in (1,2):
                            observe(trip,f'coffin-hits-{n}',f'氷の棺・残り{n}打',m.id,t)
                    attack = True
            if not cast.broken:
                read_cue(trip,observe,SNOW_CUES,cast)
        elif not boss.coffinUsed and len(basic)==2:
            attack = True
        tap(trip,actor,target,inputs,attack=attack,tolerance=tolerance)
        assert actor.hp>0 and trip.state.returns==0,(actor.hp,boss.hp,remaining,result)
    assert result and slot.phase=='respawn',(boss.hp,boss.coffinUsed,remaining,result)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,interruption=result)


def hunt_to(trip,level,*,stage=CUT,rest_hub=HUB,start_x=260):
    start = trip.state.progression.level
    prior_kills,prior_xp = trip.state.kills,trip.state.progression.killXp
    known_items = {i['id'] for i in trip.snapshot()['inventory']['items']}
    hunt = trip.lua.eval("""function(core,state,target)
        for step=1,4500 do
            core.step(state,1/60)
            if state.progression.level>=target or state.actors[state.active].hp<65
               or #state.inventory.ground>=12 then return step end
        end
        return 4500
    end""")
    if trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    ticks,sorties,sold = 0,0,[]
    for _ in range(200):
        if trip.state.progression.level>=level:
            break
        trip.travel(stage)
        trip.approach(start_x,480,stage)
        trip.act('auto')
        ticks += hunt(trip.core,trip.state,level)
        trip.act('auto')
        sorties += 1
        trip.warp(rest_hub)
        bag = trip.state.inventory
        items = bag['items']
        spare = sorted((i for i in items.values() if i.owner==0 and not i.locked),
                       key=lambda i:(i.id in known_items,i.rarity,i.itemLv,i.id))
        need = max(0,len(items)+len(bag.ground)-80)
        assert len(spare)>=need
        for item in spare[:need]:
            trip.act('artifact_sell:'+str(item.id))
            sold.append(item.id)
        if len(bag.ground):
            trip.act('artifact_recover')
            assert not len(bag.ground)
    assert trip.state.progression.level==level and trip.state.returns==0,(start,level,trip.state.progression.level)
    return dict(start=start,level=level,stage=stage,kills=trip.state.kills-prior_kills,
                xp=trip.state.progression.killXp-prior_xp,ticks=ticks,sorties=sorties,sold=sold)


def enter(trip,arena,quest,key):
    assert trip.state.story.node==HUB
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    trip.act('story_accept:'+quest)
    assert trip.state.story.quests[quest].status=='active'
    write(f'{key}-ready.json',trip.snapshot())
    assert [leg['id'] for leg in trip.travel(arena)]==[ROAD,arena]


def finish(trip,arena,boss,quest,key,combat):
    trip.travel(HUB)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss]
    trip.restore()
    assert cooldown['waitTicks']>0 and trip.snapshot()['fieldBosses'][boss]==cooldown
    assert trip.state.story.quests[quest].status=='complete' and trip.state.endgame.bosses[boss].clears==1
    write(f'{key}-complete.json',trip.snapshot())
    return dict(level=trip.state.progression.level,route=[HUB,ROAD,arena],combat=combat,
                report=trip.reports[-1],restoredCooldown=cooldown['waitTicks'])


def build():
    scenes = FieldBattleScenes(WORK)
    geometry = {LIFE:{},LION:{},SNOW:{}}

    def observe(trip,key,label,move,tick,**kwargs):
        arena=trip.state.story.node
        if key not in scenes.views[arena]:
            scenes.capture(trip,key,label,move,tick,**kwargs)
            geometry[arena][key]=verify_packed_draws(trip)

    locked=open_save(LOCKED)
    assert locked.state.progression.level==140
    locked.travel(ROAD)
    for arena,level in ((LIFE,142),(LION,144),(SNOW,148)):
        locked.confirm_lock(arena,f'必要レベル {level}')
    trip=open_save(SOURCE)
    assert trip.state.progression.level==142 and trip.state.story.quests['white-pass-ticket'].status=='complete'
    source_sha = trip.source
    enter(trip,LIFE,'immortal-construct-commission','immortal')
    result=finish(trip,LIFE,LIFE_ID,'immortal-construct-commission','immortal',fight_life(trip,observe))
    print(result,flush=True)
    first_hunt=hunt_to(trip,144)
    print(first_hunt,flush=True)
    enter(trip,LION,'flugel-commission','flugel')
    lion=finish(trip,LION,LION_ID,'flugel-commission','flugel',fight_lion(trip,observe))
    print(lion,flush=True)
    second_hunt=hunt_to(trip,148)
    print(second_hunt,flush=True)
    enter(trip,SNOW,'drifting-snow-commission','drifting-snow')
    natural=fight_snow(trip,observe,interrupt=False)
    trip=open_save(WORK/'drifting-snow-ready.json')
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    trip.travel(SNOW)
    snow=finish(trip,SNOW,SNOW_ID,'drifting-snow-commission','drifting-snow',
                dict(fight_snow(trip,observe,interrupt=True),natural=natural))
    print(snow,flush=True)
    assert all(trip.state.story.quests[q].status=='complete' for q in (
        'immortal-construct-commission','flugel-commission','drifting-snow-commission'))
    counts = {node:len(views) for node,views in scenes.views.items()}
    assert counts=={LIFE:16,LION:15,SNOW:16},counts
    assert any(mark['kind']=='effect' for part in scenes.views[LIFE]['bloom-glow']['parts']
               for mark in part.get('marks',()))
    scenes.write()
    write('route.json',{LIFE:dict(route=result['route'],saveKey='immortal'),
                        LION:dict(route=lion['route'],saveKey='flugel'),
                        SNOW:dict(route=snow['route'],saveKey='drifting-snow')})
    write('proof.json',dict(sourceSha256=source_sha,levelGates=locked.locks,
                            hunts=[first_hunt,second_hunt],immortal=result,flugel=lion,
                            driftingSnow=snow,packedGeometry=geometry))


if __name__=='__main__':
    build()
