"""Replay the snow railway and White Pass hunts and record live recovery windows."""
from argparse import ArgumentParser
import json
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import native, runtime
from test_earned_night_trial_combat import defeat
from test_earned_survey_itineraries import SurveyJourney

WORK = ROOT/'work/white-pass-boss-scenes'
HUB, ROAD, YARD = 'snezhnaya-hub', 'snezhnaya-field', 'snow-rail-transfer'
STATION, WOODS, RIDGE = 'white-pass-station', 'white-pass-woods', 'white-pass-ridge'
SWEEPER, ANTLER = 'original-snow-sweeper', 'original-frost-antler'
PATROL, PRESSURE, SUMMIT = 'snow-rail-clear', 'snow-rail-pressure', 'white-pass-summit'
SOURCES = ('earned-white-pass-ticket/ticket-reported.json', 'earned-white-pass-summit/summit-ready.json')


def write(name, data):
    (WORK/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n', 'utf8')


def hold_ally(trip):
    if not trip.state.holdAllyFire:
        trip.act('hold_ally_fire')


def capture(trip, spec, scenes, route):
    arena = spec['node']
    checkpoint = trip.snapshot()
    resumed = trip.core.restore(trip.lua.table_from(checkpoint,recursive=True),12).story.node
    write(f'{arena}-ready.json',checkpoint)
    hold_ally(trip)
    trip.cross(arena)
    slot, hero = trip.state.fieldSlots[spec['id']],trip.actor
    enemy = slot.enemy
    assert not trip.state.endgame.bosses[spec['id']] and enemy.hp == spec['hp']
    level = trip.state.progression.level
    before, mora, quest_xp = trip.totals(),trip.state.mora,trip.state.progression.questXp
    antler = spec['id'] == ANTLER
    moves = {move['id']:move for move in spec['moves']}
    probe = trip.lua.table(id=hero.id,key='normal')
    trip.approach(enemy.x-137,enemy.y,arena)
    records = {}
    controls = {(dx,jump):trip.lua.table(left=dx<0,right=dx>0,jump=jump)
                for dx in (-1,0,1) for jump in (False,True)}
    for _ in range(60*65):
        dx = enemy.x-hero.x
        steer = (1 if dx>0 else -1) if abs(dx)>151 else 0
        jump = False
        cast = slot.cast
        if cast:
            id, tick = cast.move.id,cast.tick
            move = moves[id]
            active, recover = move['windup'],move['windup']+move['activeTicks']
            if id=='SR02':
                steer = (1 if dx>0 else -1) if tick<active-12 and abs(dx)>95 else 0
            # The first cue comes just before the collision window starts.
            if tick in (active-1, active, recover) or (id=='FR03' and tick==recover+64):
                phase = trip.frame().fieldBoss
                record = records.setdefault(id,{})
                key, title = id.lower(), move['title']
                if tick==active-1 and 'warning' not in record:
                    assert phase.lane and not phase.lane.active
                    factor = trip.core.damageFactor(trip.state,probe,enemy,'physical')
                    assert factor==1
                    record['warning'] = dict(tick=tick,lane=native(phase.lane),playerHp=hero.hp,damageFactor=factor)
                    scenes.capture(trip,key+'-warning',title+'・予告',id,tick)
                elif tick==active and 'active' not in record:
                    assert phase.lane.active
                    record['active'] = dict(tick=tick,lane=native(phase.lane),bossX=enemy.x,
                                            playerX=hero.x,playerY=hero.y)
                    scenes.capture(trip,key+'-active',title+'・発動',id,tick)
                elif tick==recover and 'recovery' not in record:
                    if antler:
                        assert phase.recovering and phase.recovery.ticks == move['recoveryTicks']
                        assert phase.recovery.factor == spec['recoveryFactor']
                        details, cue = native(phase.recovery),'胸の継ぎ目が開く・反撃'
                    else:
                        assert phase.cooling and phase.pose=='vent'
                        details, cue = dict(ticks=move['coolingTicks']),'冷却に入る・反撃'
                    factor = trip.core.damageFactor(trip.state,probe,enemy,'physical')
                    assert factor==spec['recoveryFactor' if antler else 'coolingDamageFactor']==1.25
                    if move.get('travel') or move.get('kind')=='plow':
                        assert abs(cast.origin-enemy.x)>80
                    record['recovery'] = dict(tick=tick,bossX=enemy.x,playerHp=hero.hp,
                                              damageFactor=factor,**details)
                    scenes.capture(trip,key+'-recovery',title+'の後・'+cue,id,tick)
                elif tick==recover+64 and id=='FR03':
                    assert phase.recovery.ticks == move['recoveryTicks']-64
                    record['lateRecovery'] = native(phase.recovery)
                    scenes.capture(trip,key+'-late-recovery','雪の短突進の後・残り時間が減る',id,tick)

            if recover-10 <= tick < recover and not move.get('travel') and move.get('kind')!='plow':
                steer = 0
            if move['height']<=82:
                if tick==active-12:
                    trip.act('jump')
                jump = active-12 <= tick < recover
            if (len(records)==len(moves) and all('recovery' in row for row in records.values())
                    and (not antler or 'lateRecovery' in records['FR03'])):
                break
        trip.tick(1,controls[steer,jump])
        assert hero.hp>0 and trip.state.returns==before[2]
    assert set(records)==set(moves)
    assert all({'warning','active','recovery'} <= row.keys() for row in records.values())
    assert not antler or 'lateRecovery' in records['FR03']
    assert enemy.hp == spec['hp']
    if not antler:
        steam = records['SR02']
        lane = steam['active']['lane']
        assert lane['left'] < steam['active']['playerX'] < lane['right']
        assert steam['active']['playerY'] < lane['top'], steam
        assert steam['warning']['playerHp'] == steam['recovery']['playerHp']

    defeat(trip,slot,before[2],target=enemy)
    assert slot.phase=='respawn' and trip.state.endgame.bosses[spec['id']].clears==1
    totals = trip.totals()
    assert totals[0]==before[0]+1 and totals[1]>before[1] and totals[2]==before[2]
    assert trip.state.mora==mora+spec['mora']
    print(spec['name'],list(records),len(scenes.views[arena]),'live scenes',flush=True)
    return dict(route=[resumed,*route,arena],saveKey=arena,
                directScene=('fr03-recovery' if antler else 'sr01-recovery'),
                sourceSha256=trip.source,playerLevel=level,bossLevel=spec['level'],
                moves=records,heroHp=hero.hp,waitSeconds=spec['respawnTicks']//60,
                reward=dict(killXp=totals[1]-before[1],questXp=trip.state.progression.questXp-quest_xp,
                            mora=spec['mora']))


def replay_sweeper(trip, spec, scenes):
    trip.warp(HUB)
    trip.act('story_accept:'+PRESSURE)
    assert not trip.state.story.quests[PRESSURE]
    trip.act('story_accept:'+PATROL)
    hold_ally(trip)
    trip.cross(ROAD)
    trip.cross(YARD)
    carts = list(trip.state.enemies.values())
    assert len(carts)==3 and all(e.art=='sled-maintenance-cart' for e in carts)
    trip.fight(carts,trip.totals())
    assert trip.state.story.quests[PATROL].count==3
    trip.cross(ROAD)
    trip.cross(HUB)
    trip.report(PATROL)
    trip.act('story_accept:'+PRESSURE)
    trip.cross(ROAD)
    trip.cross(YARD)
    trip.confirm_lock(spec['node'],'信号')
    trip.mark(PRESSURE,1)
    trip.restore()
    assert trip.state.story.node==HUB and trip.state.story.quests[PRESSURE].count==1
    trip.cross(ROAD)
    trip.cross(YARD)
    row = capture(trip,spec,scenes,[ROAD,YARD])
    assert trip.state.story.quests[PRESSURE].count==2
    trip.mark(PRESSURE,3)
    trip.cross(YARD)
    trip.cross(ROAD)
    trip.cross(HUB)
    trip.report(PRESSURE)
    trip.restore()
    assert all(trip.state.story.quests[q].status=='complete' for q in (PATROL,PRESSURE))
    assert trip.state.endgame.bosses[SWEEPER].clears==1
    return dict(row,cartsStopped=3,signalRestored=True,locks=trip.locks,restoredClears=1,
                restoredRespawn=trip.state.fieldSlots[SWEEPER].phase=='respawn',reports=trip.reports)


def replay_antler(trip,spec,scenes):
    trip.warp(STATION)
    assert trip.state.story.quests['white-pass-trail'].status=='complete'
    assert not trip.state.story.quests[SUMMIT] and trip.core.equippedWeapon(trip.state,'traveler')=='SW07'
    trip.cross(WOODS)
    trip.cross(RIDGE)
    trip.confirm_lock(spec['node'],'終着駅')
    trip.cross(WOODS)
    trip.cross(STATION)
    trip.act('story_accept:'+SUMMIT)
    trip.cross(WOODS)
    trip.cross(RIDGE)
    row = capture(trip,spec,scenes,[WOODS,RIDGE])
    assert trip.state.story.quests[SUMMIT].count==1
    trip.mark(SUMMIT,2)
    trip.cross(RIDGE)
    trip.cross(WOODS)
    trip.cross(STATION)
    trip.report(SUMMIT)
    trip.restore()
    assert trip.state.story.quests[SUMMIT].status=='complete'
    assert trip.state.endgame.bosses[ANTLER].clears==1 and trip.core.equippedWeapon(trip.state,'traveler')=='SW07'
    trip.approach(1050,480,SUMMIT)
    assert trip.frame().storyNearbyMilestone.label=='白虹のスケッチを見返す'
    trip.act('story_collect')
    assert '青い氷柱' in trip.state.storyNotice
    return dict(row,observedRainbow=True,sketchRestored=True,locks=trip.locks,restoredClears=1,
                restoredRespawn=trip.state.fieldSlots[ANTLER].phase=='respawn',reports=trip.reports)


def build(save_root):
    engine = runtime()
    scenes = FieldBattleScenes(WORK,pose_directory='field-boss-packed/')
    specs = {spec['id']:spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    rows = {}
    for id, file, level, replay in zip((SWEEPER,ANTLER),SOURCES,(142,156),
                                       (replay_sweeper,replay_antler),strict=True):
        trip = SurveyJourney((save_root/file).resolve(),engine,select_traveler=True)
        assert trip.state.progression.level==level
        spec = specs[id]
        rows[spec['node']] = replay(trip,spec,scenes)
    assert all(row['restoredRespawn'] for row in rows.values())
    scenes.write()
    write('route.json',rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    build(parser.parse_args().save_root)
