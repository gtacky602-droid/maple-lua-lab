"""Capture earned Sunset Duel and Moon Crab sequences for the M-map comparison."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_windward_sifter_scenes import steer
from experience import CHAPTER_CLEAR_EXP, QUEST_REPORT_EXP
from field_battle_scenes import ROOT, FieldBattleScenes
from runtime import native, runtime
from test_earned_night_trial_combat import defeat
from test_earned_survey_itineraries import SurveyJourney

WORK=ROOT/'work/sunset-moon-crab-scenes'
SUNSET, CRAB='natlan-sunset-arena','nod-moon-crab-arena'
DUEL_QUEST, VAULT_QUEST='natlan-sunset-duel','nod-moon-vault-quest'
RACER_ID, CRAB_ID='original-river-racer','original-moon-crab'


def write(file, data):
    (WORK/file).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')


def controls(trip):
    return {(dx,jump,attack):trip.lua.table(left=dx<0,right=dx>0,jump=jump,attack=attack)
            for dx in (-1,0,1) for jump in (False,True) for attack in (False,True)}


def duel(trip, scenes):
    state,hero=trip.state,trip.actor
    slot=state.fieldSlots[RACER_ID]
    boss=slot.enemy
    assert boss.hp==boss.maxhp and boss.maxhp==124
    t0=state.t
    inputs=controls(trip)
    health=hero.hp
    seen={}
    opening, marks=None, None
    probe=trip.lua.table(id=hero.id,key='normal',x=hero.x)

    def sample(key, title, view):
        assert key not in seen
        tick=round((state.t-t0)*60)
        seen[key]=dict(tick=tick,move=view.move,phase=view.phase,bossX=boss.x,playerX=hero.x,playerY=hero.y,
                       playerHp=hero.hp,gauge=boss.hp)
        if view.marks:
            seen[key]['marks']=native(view.marks)
        scenes.capture(trip,key,f'{title}・勝負ゲージ {boss.hp:.0f}/{boss.maxhp:.0f}',view.move,tick,camera=390)

    for _ in range(60*28):
        frame=trip.frame()
        view=frame.storyDuel
        phase=view.phase
        target=620
        if hero.ground and hero.y>400 and 500<hero.x<680:
            trip.act('jump')
        if phase=='warning' and frame.fieldBoss and 'charge-warning' not in seen:
            assert trip.core.damageFactor(state,probe,boss,'physical')==.65
            sample('charge-warning','往復突進の予告',view)
        elif phase=='out' and view.x<690 and 'charge-out' not in seen:
            assert abs(view.x-boss.x)<.01
            sample('charge-out','水路を走る往路',view)
        elif phase=='turn' and 'charge-turn' not in seen:
            sample('charge-turn','端で折り返す',view)
        elif phase=='back' and abs(view.x-hero.x)<24 and 'charge-back' not in seen:
            assert hero.y<=390 and hero.hp==health, (hero.x,hero.y,hero.hp,view.x)
            sample('charge-back','岩棚の下を通る戻りの突進',view)
        elif phase=='opening' and 'charge-opening' not in seen:
            assert trip.core.damageFactor(state,probe,boss,'physical')==1
            sample('charge-opening','往復の後・反撃',view)
        elif phase in ('splashWarning','splash'):
            assert view.marks and len(view.marks)==2
            current=[mark.x for mark in view.marks.values()]
            if marks is None:
                marks=current
            assert current==marks and abs(marks[1]-marks[0])==126
            target=marks[0]-62
            if phase=='splashWarning' and 'jets-warning' not in seen:
                sample('jets-warning','時間差の水柱を予告',view)
            if phase=='splash':
                for index,mark in enumerate(view.marks.values(),1):
                    key=f'jets-active-{index}'
                    if mark.state=='active' and key not in seen:
                        assert abs(hero.x-mark.x)>45
                        sample(key,f'水柱・{index}本目',view)
        elif phase=='splashOpening':
            assert hero.hp==health and trip.core.damageFactor(state,probe,boss,'physical')==1
            sample('jets-opening','二本の水柱の後・反撃',view)
            opening=round((state.t-t0)*60)
            break
        trip.tick(1,inputs[steer(hero.x,target),hero.y>390,False])
    assert opening is not None and len(seen)==9, seen

    chapter=state.progression.questXp
    before,mora=trip.totals(),state.mora
    for _ in range(60*95):
        if boss.hp<=0:
            break
        dx=boss.x-hero.x
        turn=dx*hero.dir<0
        movement=(1 if dx>0 else -1) if abs(dx)>72 or turn else 0
        trip.tick(1,inputs[movement,False,abs(dx)<100 and not turn])
        assert hero.hp>0 and state.returns==before[2]
        if 0<boss.hp<boss.maxhp and 'gauge-lowered' not in seen:
            sample('gauge-lowered','攻撃が通った後',trip.frame().storyDuel)
    assert boss.hp<=0 and 'gauge-lowered' in seen
    frame=trip.frame()
    assert not frame.storyDuel and not frame.fieldBoss and frame.storyFirstClear.quest==DUEL_QUEST
    assert state.progression.questXp-chapter==CHAPTER_CLEAR_EXP['Q-NAT-M03:BOSS_FIRST']
    assert state.mora==mora and trip.totals()[1]==before[1]
    tick=round((state.t-t0)*60)
    scenes.capture(trip,'gauge-cleared','勝負ゲージ 0/124・決着','clear',tick,cleared_quest=DUEL_QUEST,camera=390)
    return dict(phases=seen,clearTick=tick,firstClearXp=state.progression.questXp-chapter,lockedMarks=marks)


def shell_fight(trip, scenes):
    state,hero=trip.state,trip.actor
    slot=state.fieldSlots[CRAB_ID]
    boss=slot.enemy
    assert boss.hp==228 and not boss.cracked
    inputs=controls(trip)
    seen={}
    hp=hero.hp
    before=trip.totals()

    def capture(key,title,id,tick):
        seen[key]=dict(tick=tick,move=id,bossX=boss.x,hp=boss.hp,cracked=bool(boss.cracked),
                       playerX=hero.x,playerY=hero.y,playerHp=hero.hp)
        scenes.capture(trip,key,title,id,tick)

    for _ in range(60*70):
        target=boss.x-90
        jump,attack=False,False
        cast=slot.cast
        if boss.cracked:
            target=max(510,min(620,boss.x-70))
            jump=hero.y>384
            if hero.ground and hero.y>400 and 405<hero.x<680:
                trip.act('jump')
        elif 'box-recovery' in seen and 'claw-recovery' in seen:
            if not cast or cast.tick>=cast.move.windup+cast.move.active:
                dx=boss.x-hero.x
                target=boss.x if hero.dir*dx<0 else boss.x-65
                attack=abs(dx)<93 and hero.dir*dx>0

        if cast:
            id,tick=cast.move.id,cast.tick
            if id=='shell-break':
                if 'shell-break' not in seen:
                    assert boss.cracked and 0<boss.hp<=114
                    capture('shell-break','殻が割れ、水晶が露出','shell-break',tick)
            else:
                move=cast.move
                at, spread=move.windup, 2*move.interval if id=='reflection' else 0
                end=at+spread+move.active
                if tick<end and id=='claw':
                    target=(cast.left+cast.right)/2
                    jump=tick>=at-13
                    if tick==at-13:
                        trip.act('jump')
                if tick<end and id=='box':
                    target=cast.right+28
                if tick==at-1 and id+'-warning' not in seen:
                    capture(id+'-warning',move.title+'・予告',id,tick)
                    seen[id+'-warning']['bounds']=[cast.left,cast.right,cast.top]
                for i in range(3 if id=='reflection' else 1):
                    key=f'{id}-active-{i+1}'
                    if tick!=at+i*(move.interval or 0) or key in seen or id+'-warning' not in seen:
                        continue
                    assert trip.frame().fieldBoss.lane.active
                    assert [cast.left,cast.right,cast.top]==seen[id+'-warning']['bounds']
                    if id=='claw':
                        assert cast.left<hero.x<cast.right and hero.y<cast.top
                    elif id=='box':
                        assert hero.x>cast.right+10
                    else:
                        assert f'反射光 {i+1}/3・' in trip.frame().fieldBoss.label
                    label=f'{i+1}拍目の発動' if id=='reflection' else '発動'
                    capture(key,move.title+'・'+label,id,tick)
                    if id=='reflection':
                        width=(cast.right-cast.left)/3
                        a=cast.origin+cast.dir*width*i
                        b=a+cast.dir*width
                        seen[key]['bounds']=[min(a,b),max(a,b),cast.top]
                if tick==end and id+'-recovery' not in seen:
                    assert hero.hp==seen[id+'-warning']['playerHp']
                    assert '反撃' in trip.frame().fieldBoss.label
                    capture(id+'-recovery',move.title+'の後・反撃',id,tick)
                    if id=='reflection':
                        break
        trip.tick(1,inputs[0 if attack else steer(hero.x,target),jump,attack])
        assert hero.hp>0 and boss.hp>0 and state.returns==before[2], (boss.hp,hero.hp)
    assert len(seen)==12 and all(seen[k]['cracked'] for k in seen if k.startswith('reflection') or k=='shell-break'), seen
    assert any(row['bounds'][0]<row['playerX']<row['bounds'][1] and row['playerY']<row['bounds'][2]
               for key,row in seen.items() if key.startswith('reflection-active'))
    retained=boss.hp
    trip.restore()
    trip.travel(CRAB)
    slot=trip.state.fieldSlots[CRAB_ID]
    assert slot.enemy.cracked and slot.enemy.hp==retained and slot.cast is None
    xp=trip.state.progression.questXp
    defeat(trip,slot,before[2],target=slot.enemy)
    xp=trip.state.progression.questXp-xp
    assert xp==CHAPTER_CLEAR_EXP['Q-NOD-M03:BOSS_FIRST']
    assert trip.state.story.quests[VAULT_QUEST].count==2
    return dict(phases=seen,restoredCrackedHp=retained,firstClearXp=xp,playerHpAtStart=hp)


def ready(trip, arena, direct, **entry):
    checkpoint=trip.snapshot()
    previous=trip.state
    try:
        trip.state=trip.core.restore(trip.lua.table_from(checkpoint,recursive=True),12)
        route=trip.guide(arena)
        assert route['status']=='ready',route
        stops=[trip.state.story.node,*(leg['id'] for leg in route['stops'])]
    finally:
        trip.state=previous
    write(arena+'-ready.json',checkpoint)
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')
    level=trip.state.progression.level
    trip.cross(arena)
    return dict(route=stops,saveKey=arena,directScene=direct,playerLevel=level,sourceSha256=trip.source,**entry)


def build(save_root):
    engine=runtime()
    scenes=FieldBattleScenes(WORK,pose_directory='field-boss-packed/')
    rows={}
    trip=SurveyJourney((save_root/'natlan-saurian-scenes/yumka-complete.json').resolve(),engine,select_traveler=True)
    assert trip.state.story.quests['natlan-two-trials'].status=='complete' and trip.state.story.quests[DUEL_QUEST] is None
    trip.warp('natlan-hub')
    trip.act('story_accept:'+DUEL_QUEST)
    trip.travel('natlan-duel-entry')
    trip.mark(DUEL_QUEST,1)
    trip.cross('natlan-sunset-review')
    trip.mark(DUEL_QUEST,2)
    rows[SUNSET]=ready(trip,SUNSET,'jets-active-2',entryShelves=[[1310,390]])
    rows[SUNSET].update(combat=duel(trip,scenes))
    trip.mark(DUEL_QUEST,4)
    trip.cross('natlan-sunset-rostrum')
    trip.mark(DUEL_QUEST,5)
    trip.cross('natlan-hub')
    trip.report(DUEL_QUEST)
    trip.restore()
    trip.cross('natlan-sunset-rostrum')
    trip.approach(853,390,'夕映えの記録')
    trip.act('story_collect')
    assert trip.state.storyNotice.startswith('夕映えの記録')
    rows[SUNSET].update(restoredClears=1,restoredReports=[DUEL_QUEST],report=trip.reports[-1])
    assert trip.state.endgame.bosses[RACER_ID].clears==1 and trip.reports[-1]['xp']==QUEST_REPORT_EXP['Q-NAT-M03']
    print('水走者',len(scenes.views[SUNSET]),rows[SUNSET]['route'],flush=True)

    trip=SurveyJourney((save_root/'earned-nod-moon-paths/verified-wood-wood-complete.json').resolve(),engine,select_traveler=True)
    assert trip.state.story.quests['nod-moon-crossroads'].status=='complete' and trip.state.story.quests[VAULT_QUEST] is None
    trip.warp('nod-town')
    trip.act('story_accept:'+VAULT_QUEST)
    trip.cross('nod-moon-cave-mouth')
    trip.mark(VAULT_QUEST,1)
    rows[CRAB]=ready(trip,CRAB,'reflection-active-3')
    rows[CRAB].update(combat=shell_fight(trip,scenes))
    trip.cross('nod-moon-vault')
    trip.mark(VAULT_QUEST,3)
    artifacts=trip.state.inventory['items']
    free_slot=None
    if len(artifacts)==80:
        disposable=next(item for item in artifacts.values() if not item.owner)
        free_slot=disposable.id
        trip.cross('nod-town')
        trip.act('artifact_sell:'+str(free_slot))
        assert len(trip.state.inventory['items'])==79
        trip.travel('nod-moon-vault')
    trip.approach(657,480,'剣闘士の羽')
    trip.act('story_collect')
    assert trip.state.story.quests[VAULT_QUEST].storyChoice=='feather'
    trip.cross('nod-town')
    before=trip.state.progression.questXp,trip.state.mora,trip.state.inventory.upgradeOre
    trip.act('story_report:'+VAULT_QUEST)
    after=trip.state.progression.questXp,trip.state.mora,trip.state.inventory.upgradeOre
    assert (after[0]-before[0],after[1],after[2])==(QUEST_REPORT_EXP['Q-NOD-M03'],before[1],before[2])
    trip.act('story_report:'+VAULT_QUEST)
    assert after==(trip.state.progression.questXp,trip.state.mora,trip.state.inventory.upgradeOre)
    trip.restore()
    assert trip.state.story.quests[VAULT_QUEST].status=='complete' and trip.state.endgame.bosses[CRAB_ID].clears==1
    report=dict(quest=VAULT_QUEST,xp=after[0]-before[0],mora=0)
    rows[CRAB].update(restoredClears=1,restoredReports=[VAULT_QUEST],report=report,
                      rewardChoice='feather',soldTestArtifact=free_slot)
    print('月殻の大ヤドカニ',len(scenes.views[CRAB]),rows[CRAB]['route'],flush=True)
    scenes.write()
    write('route.json',rows)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    build(parser.parse_args().save_root)
