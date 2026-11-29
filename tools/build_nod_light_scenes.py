"""Replay the last three numbered Nod-Krai field bosses and capture their atlas views."""

import json
from hashlib import sha256

from build_atocpan_boss_scenes import controls, motion
from build_nod_machine_scenes import HUB, ROAD, armed
from build_spirit_duckle_scenes import open_save
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws


WORK = ROOT / 'work/nod-light-scenes'
SOURCE = ROOT / 'work/nod-machines-scenes/frostnight-herra-complete.json'
QUESTS = WORK / 'quests'
NIGHT, FLY, GECKO = 'nod-nightmare-shore', 'nod-moonfly-hollow', 'nod-gecko-depths'
NIGHT_ID, FLY_ID, GECKO_ID = 'boss-22150101', 'boss-26301101', 'boss-26302101'
NIGHT_CUES = {
    ('FWN01', 60): ('horn-warning', '刃角の突進・進路の予告'),
    ('FWN01', 113): ('horn-dash', '刃角の突進・進行中'),
    ('FWN01', 160): ('horn-recover', '刃角の突進を終える・反撃'),
    ('FWN02', 64): ('rift-warning', '裂け目からの奇襲・再出現位置の予告'),
    ('FWN02', 104): ('rift-hidden', '本体が潜り、裂け目の印だけが残る'),
    ('FWN02', 126): ('rift-emerge', '裂け目から本体が現れる'),
    ('FWN02', 150): ('rift-hit', '裂け目からの奇襲・攻撃'),
    ('FWN03', 72): ('fishers-deploy', '闇の漁師が二体現れる'),
    ('FWN03', 162): ('fisher-first', '闇の漁師①が攻撃'),
    ('FWN03', 235): ('fisher-second', '闇の漁師②が攻撃'),
    ('FWN03', 305): ('fishers-expire', '漁師が消え、深淵放出の範囲が残る'),
    ('FWN03', 332): ('discharge', '深淵放出・床の印から退避'),
    ('FWN03', 365): ('discharge-recover', '深淵放出を終える・反撃'),
}
FLY_CUES = {
    ('FMF01', 59): ('kick-warning', '二連の回し蹴り・予告'),
    ('FMF01', 106): ('kick-first', '二連の回し蹴り・一撃目'),
    ('FMF01', 173): ('kick-second', '二連の回し蹴り・二撃目'),
    ('FMF02', 65): ('bolts-warning', '二つの月光弾・一撃目の予告'),
    ('FMF02', 119): ('bolts-first', '二つの月光弾・一撃目'),
    ('FMF02', 187): ('bolts-second', '二つの月光弾・二撃目'),
    ('FMF03', 71): ('grass-warning', '草の羽・一波目の予告'),
    ('FMF03', 139): ('grass-wave', '草の羽・一波目'),
    ('FMF03', 177): ('fire-warning', '炎の羽・二波目の予告'),
    ('FMF03', 223): ('fire-wave', '炎の羽・二波目'),
    ('FMF03', 252): ('charge-warning', '繭に集光・三波目の予告'),
    ('FMF03', 308): ('charge-release', '繭から三波目が放たれる'),
    ('FMF03', 341): ('wing-recover', '羽がほどける・反撃'),
}
GECKO_CUES = {
    ('FMG01', 60): ('tail-warning', '月石尾の二連薙ぎ・予告'),
    ('FMG01', 111): ('tail-first', '月石尾の二連薙ぎ・一撃目'),
    ('FMG01', 180): ('tail-second', '月石尾の二連薙ぎ・二撃目'),
    ('FMG02', 67): ('leap-warning', '岩尾の跳び込み・着地点の予告'),
    ('FMG02', 108): ('leap-air', '岩尾の跳び込み・空中'),
    ('FMG02', 132): ('leap-land', '岩尾の跳び込み・着地'),
    ('FMG03', 72): ('sweep-warning', '空虚な掃蕩・予告'),
    ('FMG03', 91): ('anchor-open', '錨月の岩が出る・残り5層'),
    ('FMG03', 308): ('anchor-expired', '岩が消え、掃蕩の範囲が残る'),
    ('FMG03', 332): ('sweep', '空虚な掃蕩・発動'),
    ('FMG03', 365): ('sweep-recover', '空虚な掃蕩を終える・反撃'),
}
GROUND = 480


def write(file, data):
    (WORK/file).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


def grounded_inputs(trip):
    return {dx:trip.lua.table(left=dx<0,right=dx>0) for dx in (-1,0,1)}


def observe(trip, capture, cues, cast, **kwargs):
    cue = cues.get((cast.move.id,cast.tick))
    if cue:
        capture(trip,*cue,cast.move.id,cast.tick,**kwargs)


def fight_nightmare(trip,capture):
    slot = trip.state.fieldSlots[NIGHT_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-102,GROUND,NIGHT)
    hp, start = actor.hp, trip.state.t
    grounded, air = grounded_inputs(trip), controls(trip)
    release, interrupted, ready = None,None,False
    lane, before_hp, rift, single = None,None,None,False
    for _ in range(8600):
        if boss.hp<=0:
            break
        cast = slot.cast
        target, ground = boss.x,False
        if cast and not cast.reposition:
            move,tick = cast.move.id,cast.tick
            units = [(i,u) for i,u in cast.summons.items() if u.hp>0] if cast.summons else []
            subjects = [dict(id=f'nightmare-fisher-{i}', name=f'闇の漁師 {i}') for i,_ in units]
            if not cast.broken:
                observe(trip,capture,NIGHT_CUES,cast,trailing=subjects)
            if move=='FWN01' and cast.left and tick<cast.move.recover:
                target,ground = cast.origin-cast.dir*97,True
            if move=='FWN02' and cast.left:
                if tick<190:
                    side = 1 if cast.destination<cast.origin else -1
                    target = cast.origin+side*101
                    ground = True
                if tick==126:
                    assert boss.x==cast.destination
                    rift = cast.destination
            if move=='FWN03' and cast.left:
                if release is None:
                    assert not cast.broken
                    if tick==60:
                        lane,before_hp = (cast.left,cast.right),actor.hp
                    target,ground = boss.x-cast.dir*111,tick<365
                    if tick==360:
                        assert not cast.summons and cast.defeatedFishers==0
                        assert actor.hp==before_hp and lane==(cast.left,cast.right)
                        release = dict(lane=lane,damage=0,defeated=0)
                elif cast.broken:
                    if interrupted is None:
                        assert boss.form=='down' and cast.defeatedFishers==2 and single
                        capture(trip,'fisher-interrupted','漁師2体を倒し、放出を中断して転倒',move,tick)
                        interrupted = dict(tick=tick,defeated=2)
                    if tick-cast.broken==cast.move.downTicks:
                        capture(trip,'fisher-stand','転倒から立ち上がる',move,tick)
                        ready = True
                elif not interrupted:
                    if cast.defeatedFishers==1 and not single:
                        capture(trip,'one-fisher','漁師を一体撃破・残り一体',move,tick,trailing=subjects)
                        single = True
                    if units:
                        index,unit = units[-1]
                        desired = unit.x+cast.dir*(65 if index==2 else 86)
                        ground = True
                        target = desired
                        clearance = cast.dir*(actor.x-unit.x)
                        facing = actor.dir==-cast.dir
                        minimum = (32 if index==2 else 70)+(0 if facing else 8)
                        if minimum<=clearance<=110:
                            target = actor.x if facing else unit.x
                            if armed(actor,unit.x,110):
                                trip.act('normal')
                    elif tick<cast.move.deploy:
                        target,ground = cast.fisherLanes[2].x+cast.dir*65,True
                    elif tick<cast.move.recover:
                        target,ground = boss.x-cast.dir*111,True
        step = motion(actor,target,15 if target!=boss.x else 82)
        attack = ready and armed(actor,boss.x,118)
        trip.tick(1,grounded[step] if ground else air[step,attack])
        assert actor.hp>0 and trip.state.returns==0,(move,tick,actor.x,target,actor.hp,boss.hp,
                                                   release,interrupted,single,ready)
    assert release and interrupted and rift and slot.phase=='respawn',(boss.hp,release,interrupted,single)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,rift=rift,
                natural=release,interrupted=interrupted)


def fight_fly(trip,capture):
    slot = trip.state.fieldSlots[FLY_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-101,GROUND,FLY)
    hp,start = actor.hp,trip.state.t
    grounded,air = grounded_inputs(trip),controls(trip)
    wave_hp,natural,bound,healed,ready = None,None,None,None,False
    for _ in range(6500):
        if boss.hp<=0:
            break
        cast = slot.cast
        target,ground = boss.x,False
        if cast and not cast.reposition:
            move,tick = cast.move.id,cast.tick
            observe(trip,capture,FLY_CUES,cast)
            if move=='FMF03' and cast.waves:
                move_data = cast.move
                if tick==move_data.lock:
                    wave_hp = actor.hp
                first = cast.waves[1]
                if natural is None:
                    target,ground = boss.x-cast.dir*106,True
                    if tick==move_data.recover:
                        assert actor.hp==wave_hp
                        natural = [dict(element=w.element,left=w.left,right=w.right) for w in cast.waves.values()]
                elif tick<move_data.recover:
                    mark = trip.core.radiantCocoonEffect(trip.state,1)
                    if mark and bound is None:
                        assert mark.bound and actor.hp<wave_hp
                        bound = dict(tick=tick,hp=actor.hp,remaining=trip.core.radiantCocoonRemaining(trip.state,mark))
                        capture(trip,'cocoon-bound','草の波が当たり、旅人に集光の繭',move,tick,include_cocoons=True)
                        trip.act('slot1')
                    elif bound and healed is None and mark is None and actor.hp>bound['hp']:
                        healed = dict(tick=tick,hp=actor.hp,full=actor.hp==actor.maxhp,skill='SK18')
                        assert not healed['full']
                        capture(trip,'cocoon-healed','少し回復し、旅人の集光の繭が解除',move,tick,include_cocoons=True)
                    target = boss.x-cast.dir*94 if healed else (first.left+first.right)/2
                    ground = True
                elif healed:
                    ready = True
        step = motion(actor,target,14 if target!=boss.x else 78)
        attack = ready and armed(actor,boss.x,115)
        trip.tick(1,grounded[step] if ground else air[step,attack])
        assert actor.hp>0 and trip.state.returns==0
    assert natural and bound and healed and slot.phase=='respawn',(boss.hp,natural,bound,healed)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                avoided=natural,bound=bound,healed=healed)


def fight_gecko(trip,capture):
    slot = trip.state.fieldSlots[GECKO_ID]
    boss, actor = slot.enemy, trip.actor
    trip.approach(boss.x-105,GROUND,GECKO)
    hp,start = actor.hp,trip.state.t
    grounded,air = grounded_inputs(trip),controls(trip)
    natural,interrupted,ready = None,None,False
    lane,before_hp,warm_hp = None,None,None
    layers = []
    anchor_part = [dict(id='moongecko-moonstone-anchor',name='錨月の岩')]
    for _ in range(7800):
        if boss.hp<=0:
            break
        cast = slot.cast
        target,ground = boss.x,False
        if cast and not cast.reposition:
            move,tick = cast.move.id,cast.tick
            if not cast.broken:
                observe(trip,capture,GECKO_CUES,cast,trailing=anchor_part if cast.rock else ())
            if move=='FMG01' and cast.left and tick<cast.move.recover:
                target,ground = cast.origin-cast.dir*96,True
            if move=='FMG02' and cast.left and tick<140:
                side = 1 if cast.center<cast.origin else -1
                target,ground = cast.origin+side*105,True
            if move=='FMG03' and cast.left:
                m = cast.move
                if natural is None:
                    if tick==m.lock:
                        lane = (cast.left,cast.right)
                    target,ground = boss.x-cast.dir*106,tick<365
                    if tick==m.anchorClose:
                        assert not cast.rock and not cast.broken
                        before_hp = actor.hp
                    if tick==m.recover:
                        assert actor.hp==before_hp and lane==(cast.left,cast.right)
                        natural = dict(lane=lane,damage=0)
                elif cast.broken:
                    age = tick-cast.broken
                    if interrupted is None:
                        assert boss.form=='down' and layers==[5,3,2,1] and boss.hp==warm_hp,(layers,boss.hp,warm_hp)
                        capture(trip,'anchor-broken','岩の5層を壊し、掃蕩を止めて転倒',move,tick)
                        interrupted = dict(tick=tick,layers=[*layers,0],bossHp=warm_hp,geoSkill='SK05')
                    if age==180:
                        capture(trip,'anchor-stand','転倒から立ち上がる',move,tick)
                        ready = True
                elif cast.rock:
                    rock = cast.rock
                    desired = rock.x+cast.dir*107
                    target,ground = desired,True
                    if rock.layers not in layers:
                        layers.append(rock.layers)
                        if rock.layers==5:
                            warm_hp = boss.hp
                        else:
                            capture(trip,f'anchor-layer-{rock.layers}',f'錨月の岩・残り{rock.layers}層',move,tick,
                                    trailing=anchor_part)
                    facing = actor.dir==-cast.dir
                    clearance = cast.dir*(actor.x-rock.x)
                    if (83 if facing else 91)<=clearance<=114:
                        target = actor.x if facing else rock.x
                        if armed(actor,rock.x,114) and not trip.state.macro:
                            if rock.layers==5 and (actor.cd.SK05 or 0)<=0:
                                trip.act('slot2')
                            elif rock.layers<5 and (actor.cd.normal or 0)<=0:
                                trip.act('normal')
        step = motion(actor,target,11 if target!=boss.x else 82)
        attack = ready and armed(actor,boss.x,115)
        trip.tick(1,grounded[step] if ground else air[step,attack])
        assert actor.hp>0 and trip.state.returns==0,(move,tick,actor.x,target,actor.hp,boss.hp,natural,layers)
    assert natural and interrupted and slot.phase=='respawn',(boss.hp,natural,interrupted,layers)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                natural=natural,interrupted=interrupted)


def earn_last_level(trip):
    """Reach the last gate with ordinary hunting on the known spruce route."""
    level = trip.state.progression.level
    assert 130<=level<132,level
    spruce,parent = 'nod-north-spruce-shelves','nod-wp-88145'
    arrival = trip.travel(parent)
    prior_items = {item['id'] for item in trip.snapshot()['inventory']['items']}
    prior_kills,prior_xp = trip.state.kills,trip.state.progression.killXp
    hunt = trip.lua.eval("""function(core,state)
        for tick=1,4500 do
            core.step(state,1/60)
            if state.progression.level >= 132 or state.actors[state.active].hp < 65
               or #state.inventory.ground >= 12 then return tick end
        end
        return 4500
    end""")
    ticks,sold,sorties = 0,[],0
    if trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    for _ in range(80):
        if trip.state.progression.level==132:
            break
        trip.cross(spruce)
        trip.approach(410,GROUND,spruce)
        trip.act('auto')
        ticks += hunt(trip.core,trip.state)
        trip.act('auto')
        sorties += 1
        trip.warp(HUB)
        bag = trip.state.inventory
        slots = max(0,len(bag['items'])+len(bag.ground)-80)
        spare = sorted((i for i in bag['items'].values() if i.owner==0 and not i.locked),
                       key=lambda i:(i.id in prior_items,i.rarity,i.itemLv,i.id))
        assert len(spare)>=slots,(len(spare),slots)
        for item in spare[:slots]:
            trip.act('artifact_sell:'+str(item.id))
            sold.append(item.id)
        if len(bag.ground):
            trip.act('artifact_recover')
            assert not len(bag.ground)
        if trip.state.progression.level<132:
            trip.warp(parent)
    assert trip.state.progression.level==132 and trip.state.story.node==HUB
    trip.act('hold_ally_fire')
    return dict(stage=spruce,route=[s['id'] for s in arrival]+[spruce],fromLevel=level,toLevel=132,
                kills=trip.state.kills-prior_kills,killXp=trip.state.progression.killXp-prior_xp,
                ticks=ticks,sorties=sorties,sold=sold)


def replay(trip,stage,boss,key,quest,fight,capture):
    route = [HUB,ROAD,stage]
    level = trip.state.progression.level
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    trip.act('story_accept:'+quest)
    assert trip.state.story.node==HUB and trip.state.story.quests[quest].status=='active'
    write(f'{key}-ready.json',trip.snapshot())
    assert [HUB,*(leg['id'] for leg in trip.travel(stage))]==route
    kills = trip.state.kills
    combat = fight(trip,capture)
    assert trip.state.kills==kills+1
    trip.travel(HUB)
    trip.report(quest)
    cooldown = trip.snapshot()['fieldBosses'][boss]
    trip.restore()
    assert cooldown['waitTicks']>0 and trip.snapshot()['fieldBosses'][boss]==cooldown
    assert trip.state.story.quests[quest].status=='complete' and trip.state.endgame.bosses[boss].clears==1
    write(f'{key}-complete.json',trip.snapshot())
    return dict(level=level,route=route,combat=combat,report=trip.reports[-1],restoredCooldown=cooldown['waitTicks'])


def build():
    scenes = FieldBattleScenes(WORK)
    geometry = {NIGHT:{},FLY:{},GECKO:{}}

    def capture(trip,key,label,move,tick,**kwargs):
        arena = trip.state.story.node
        if key not in scenes.views[arena]:
            scenes.capture(trip,key,label,move,tick,**kwargs)
            geometry[arena][key] = verify_packed_draws(trip)

    locked = open_save(SOURCE)
    assert locked.state.progression.level==128
    locked.travel(ROAD)
    locked.confirm_lock(FLY,'必要レベル 130')
    locked.confirm_lock(GECKO,'必要レベル 132')

    chain = []
    raw = SOURCE.read_bytes()
    for name in ('appraisal','rumor','bloom','patrol'):
        report = json.loads((QUESTS/f'{name}-browser.json').read_bytes())
        assert report['sourceSha256']==sha256(raw).hexdigest()
        raw = (QUESTS/f'{name}-complete.json').read_bytes()
        chain.append(dict(quest=name,sourceSha256=report['sourceSha256'],outputSha256=sha256(raw).hexdigest(),
                          level=json.loads(raw)['progression']['level']))

    trip = open_save(QUESTS/'patrol-complete.json')
    assert 130<=trip.state.progression.level<132
    trip.travel(HUB)
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    assert all(trip.core.growthSkillCondition(trip.state,skill) is True for skill in ('SK18','SK05'))
    ok,_ = trip.core.configure(trip.state,trip.lua.table_from([['SK18'],['SK05'],[],[],[],[],[],[]],recursive=True))
    assert ok
    night = replay(trip,NIGHT,NIGHT_ID,'nightmare','whisperer-nightmares-commission',fight_nightmare,capture)
    print(night,flush=True)
    fly = replay(trip,FLY,FLY_ID,'moonfly','moonfly-commission',fight_fly,capture)
    print(fly,flush=True)
    farm = earn_last_level(trip)
    print(farm,flush=True)
    gecko = replay(trip,GECKO,GECKO_ID,'moongecko','moongecko-commission',fight_gecko,capture)
    print(gecko,flush=True)
    assert {node:len(views) for node,views in scenes.views.items()}=={NIGHT:16,FLY:15,GECKO:16}
    assert not scenes.views[NIGHT]['rift-hidden']['parts']
    assert any(mark.get('text')=='集光の繭' for mark in scenes.views[FLY]['cocoon-bound']['captions'])
    assert not any(mark.get('text')=='集光の繭' for mark in scenes.views[FLY]['cocoon-healed'].get('captions',()))
    assert all(trip.state.story.quests[q].status=='complete' for q in (
        'whisperer-nightmares-commission','moonfly-commission','moongecko-commission','nod-lantern-patrol'))
    scenes.write()
    write('route.json',{NIGHT:dict(route=night['route'],saveKey='nightmare'),
                        FLY:dict(route=fly['route'],saveKey='moonfly'),
                        GECKO:dict(route=gecko['route'],saveKey='moongecko')})
    write('proof.json',dict(levelGates=locked.locks,originSha256=locked.source,questChain=chain,
                            farm=farm,nightmare=night,moonfly=fly,moongecko=gecko,packedGeometry=geometry))


if __name__=='__main__':
    build()
