"""Record the Wavebinder fight and the Lv150–153 route through Novokichev."""

import json

from build_snez_boss_scenes import controls, hunt_to, tap
from build_spirit_duckle_scenes import open_save
from field_battle_scenes import ROOT, FieldBattleScenes, verify_packed_draws
from test_earned_survey_itineraries import quests, walk_objectives


WORK = ROOT/'work/wavebinder-atlas-scenes'
SOURCE = ROOT/'work/earned-white-pass-snow/snow-complete.json'
STATION, WOODS = 'white-pass-station', 'white-pass-woods'
TOWN, FIELD = 'snezhnaya-hub', 'snezhnaya-field'
HUB, ROAD, ARENA = 'novokichev-camp', 'novokichev-depth', 'wavebinder-tide-cavern'
BOSS, QUEST = 'boss-25134601','wavebinder-commission'
SURVEY, WIRE = 'novokichev-survey','sne-mapped-works-wire'
FREIGHT, ENTRY = 'sne-wp-106204','sne-wp-106200'
ELECTRO = 'SK09'
CUES = {
    ('WB01',58): ('sweep-ready','錨の二連薙ぎ・予告線'),
    ('WB01',110): ('sweep-first','錨の二連薙ぎ・一撃目'),
    ('WB01',181): ('sweep-second','錨の二連薙ぎ・二撃目'),
    ('WB01',218): ('sweep-recover','錨の二連薙ぎが終わる・反撃'),
    ('WB02',64): ('throw-ready','投錨・着地点の予告'),
    ('WB02',101): ('throw-air','投げた錨が弧を描く'),
    ('WB02',133): ('throw-landing','投錨・着弾'),
    ('WB02',159): ('anchor-rest','錨が床に残り、引き戻す線を示す'),
    ('WB02',188): ('chain-reel','鎖に沿って錨が戻り始める'),
    ('WB02',211): ('chain-hit','引き戻す錨・鎖沿いを攻撃'),
    ('WB02',251): ('throw-recover','錨が手元に戻る・反撃'),
    ('WB03',63): ('drink-open','杯を掲げる・中断0／4'),
    ('WB03',249): ('triple-ready','飲み終え、三連錨の範囲を予告'),
    ('WB03',294): ('triple-first','勇躍の三連錨・一撃目'),
    ('WB03',360): ('triple-second','勇躍の三連錨・二撃目'),
    ('WB03',426): ('triple-third','勇躍の三連錨・三撃目'),
    ('WB03',463): ('triple-recover','三連錨が終わる・反撃'),
}


def write(name, data):
    (WORK/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def fight(trip, observe):
    slot = trip.state.fieldSlots[BOSS]
    boss,actor = slot.enemy,trip.actor
    trip.approach(boss.x-102,480,ARENA)
    start,hp = trip.state.t,actor.hp
    inputs = controls(trip)
    natural,interrupted,throw = None,None,{}
    scores, samples = [], {}
    thunder_cast = False
    for _ in range(9000):
        if boss.hp<=0:
            break
        cast = slot.cast
        target,attack,tolerance = boss.x,interrupted is not None,82
        if cast and not cast.reposition:
            m,t = cast.move,cast.tick
            cue = CUES.get((m.id,t))
            if cue and not cast.broken:
                observe(trip,*cue,m.id,t)
            if m.kind=='throw' and not throw and t<m.lock:
                # Use the normal movement controls to set a clear long throw for the comparison.
                target,tolerance = cast.origin+cast.dir*205,10
            if m.kind=='throw' and cast.center and not throw:
                if t==m.lock:
                    landing = (cast.left,cast.right)
                    chain = (cast.pullLeft,cast.pullRight)
                    before_throw = actor.hp
                    samples.clear()
                if t in (101,133,188,211):
                    anchor = trip.frame().fieldBoss.wavebinder.anchor
                    samples[t] = (anchor.x,anchor.y)
                if t==m.recover:
                    assert actor.hp==before_throw and len(samples)==4,(actor.hp,before_throw,samples)
                    assert samples[101][1]<480 and samples[133]==(cast.center,480)
                    assert abs(cast.center-cast.origin)>110,(cast.center,cast.origin)
                    assert abs(samples[211][0]-cast.origin)<abs(samples[188][0]-cast.origin)
                    assert (cast.left,cast.right)==landing and (cast.pullLeft,cast.pullRight)==chain
                    throw = dict(landing=landing,chain=chain,damage=0,anchors=samples.copy())
            if m.kind=='drinkSweep' and cast.left:
                if natural is None:
                    target,tolerance = cast.origin-cast.dir*111,13
                    if t==m.lock:
                        before_drink = actor.hp
                        drink_lane = (cast.left,cast.right)
                    if t==m.recover:
                        assert actor.hp==before_drink and cast.hits==0 and not cast.broken
                        assert drink_lane==(cast.left,cast.right)
                        natural = dict(damage=0,lane=drink_lane,strikes=[w[1] for w in m.active.values()])
                elif cast.broken and interrupted is None:
                    assert scores==[0,1,3] and cast.hits==4 and boss.form=='recover',scores
                    interrupted = dict(tick=t,score=[*scores,cast.hits],electroSkill=ELECTRO)
                    observe(trip,'drink-interrupted','4打分を当て、三連錨を中断',m.id,t)
                elif interrupted is None and m.open<=t<m.close:
                    if cast.hits not in scores:
                        scores.append(cast.hits)
                        if cast.hits in (1,3):
                            observe(trip,f'drink-hits-{cast.hits}',f'熱い飲み物・中断 {cast.hits}／4',m.id,t)
                    if cast.hits==1:
                        if not thunder_cast and abs(boss.x-actor.x)<115 and (boss.x-actor.x)*actor.dir>0 and actor.lock<=0:
                            assert not trip.state.macro and (actor.cd[ELECTRO] or 0)<=0
                            trip.act('slot1')
                            thunder_cast = True
                    else:
                        attack = True
            elif interrupted is None and t>=m.lock and t<m.recover:
                side = (1 if cast.center>cast.origin else -1) if cast.center else cast.dir
                target,tolerance = cast.origin-side*118,13
        tap(trip,actor,target,inputs,attack=attack,tolerance=tolerance)
        assert actor.hp>0 and trip.state.returns==0,(actor.hp,boss.hp,throw,natural,interrupted)
    assert throw and natural and interrupted and slot.phase=='respawn',(boss.hp,natural,interrupted,scores)
    return dict(seconds=round(trip.state.t-start,2),hpBefore=hp,hpAfter=actor.hp,
                throw=throw,natural=natural,interruption=interrupted)


def build():
    scenes = FieldBattleScenes(WORK)
    packed = {}

    def observe(trip,key,label,move,tick):
        if key not in scenes.views[ARENA]:
            scenes.capture(trip,key,label,move,tick)
            packed[key] = verify_packed_draws(trip)

    trip = open_save(SOURCE)
    assert trip.state.progression.level==150 and trip.state.story.node==STATION
    assert trip.state.story.quests['sne-snow-match-quest'].status=='complete'
    trip.warp(TOWN)
    approach = [TOWN,*(leg['id'] for leg in trip.travel(HUB))]
    assert approach==[TOWN,FIELD,HUB]
    survey = walk_objectives(trip,quests[SURVEY])
    trip.travel(ROAD)
    trip.confirm_lock(ARENA,'必要レベル 152')
    trip.warp(STATION)
    first_hunt = hunt_to(trip,152,stage=WOODS,rest_hub=STATION)
    trip.warp(HUB)
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    assert trip.core.growthSkillCondition(trip.state,ELECTRO) is True
    assert trip.core.configure(trip.state,trip.lua.table_from([[ELECTRO],[],[],[],[],[],[],[]],recursive=True))[0]
    original_weapon = trip.core.equippedWeapon(trip.state,'traveler')
    original_attack = trip.actor.atk
    trip.act('weapon_equip:traveler:SW04')
    trial_attack = trip.actor.atk
    assert 0<trial_attack<70 and trial_attack<original_attack
    trip.act('story_accept:'+QUEST)
    write('wavebinder-ready.json',trip.snapshot())
    route = [HUB,*(leg['id'] for leg in trip.travel(ARENA))]
    assert route==[HUB,ROAD,ARENA]
    kills = trip.state.kills
    combat = fight(trip,observe)
    assert trip.state.kills==kills+1
    trip.travel(HUB)
    trip.act('weapon_equip:traveler:'+original_weapon)
    assert trip.actor.atk==original_attack
    trip.report(QUEST)
    cooldown = trip.snapshot()['fieldBosses'][BOSS]
    trip.restore()
    assert trip.snapshot()['fieldBosses'][BOSS]==cooldown and cooldown['waitTicks']>0
    assert trip.state.endgame.bosses[BOSS].clears==1
    write('wavebinder-complete.json',trip.snapshot())
    battle_report = trip.reports[-1]
    print('Wavebinder at Lv152',combat,battle_report,flush=True)

    trip.travel(FREIGHT)
    trip.confirm_lock(ENTRY,'必要レベル 153')
    trip.warp(STATION)
    next_hunt = hunt_to(trip,153,stage=WOODS,rest_hub=STATION)
    trip.warp(HUB)
    write('wire-ready.json',trip.snapshot())
    wire = walk_objectives(trip,quests[WIRE])
    assert wire['objectives']==5
    wire_report = trip.reports[-1]
    trip.restore()
    for key in (SURVEY,QUEST,WIRE):
        assert trip.state.story.quests[key].status=='complete'
    assert trip.state.endgame.bosses[BOSS].clears==1 and trip.state.returns==0
    write('wire-complete.json',trip.snapshot())
    print('Lv153 wire survey',wire_report,[first_hunt['kills'],next_hunt['kills']],flush=True)

    views = scenes.views[ARENA]
    assert len(views)==20,list(views)
    for key in ('throw-air','throw-landing','anchor-rest','chain-reel','chain-hit'):
        assert views[key]['parts'][0]['id']=='wavebinder-thrown-anchor-1'
    assert (views['throw-air']['parts'][0]['hover']>0
            and views['throw-landing']['parts'][0]['hover']==0)
    scenes.write()
    write('route.json',{ARENA:dict(route=route,saveKey='wavebinder')})
    write('proof.json',dict(sourceSha256=trip.source,approach=approach,approachSurvey=survey,
                            gates=trip.locks,hunts=[first_hunt,next_hunt],entryLevel=152,route=route,
                            battle=combat,battleReport=battle_report,restoredCooldown=cooldown['waitTicks'],
                            trialWeapon=dict(weapon='SW04',attack=trial_attack,restored=original_weapon),
                            wire=wire,wireReport=wire_report,packed=packed))


if __name__=='__main__':
    build()
