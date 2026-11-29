"""Replay the windworks and stopover quests and record live attack windows."""
from argparse import ArgumentParser
import json
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import native, runtime
from test_earned_branch_quests import DORN, FLAGS, WIND_STAIRS, WIND_QUESTS, windward
from test_earned_highland_quests import ochkanatlan
from test_earned_night_trial_combat import defeat
from test_earned_survey_itineraries import SurveyJourney

WORK = ROOT/'work/windward-sifter-scenes'
DOCK, STEPS, COURT = 'ochkanatlan-dock', 'ochka-tide-stairs', 'ochka-patched-court'
TOWER, SIFTER = 'original-windward-tower', 'original-rubble-sifter'
SOURCES = ('earned-seven-strike/lv175-save.json','earned-postgame-goal/lv185-save.json')


def write(name, data):
    (WORK/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')


def steer(x, target, tolerance=8):
    delta = target-x
    return (1 if delta>0 else -1) if abs(delta)>tolerance else 0


def fight(trip, arena, spec, scenes):
    slot, hero = trip.state.fieldSlots[spec['id']],trip.actor
    boss = slot.enemy
    assert boss.hp==spec['hp'] and not trip.state.endgame.bosses[spec['id']]
    trip.approach(boss.x-116,480,arena)
    before,mora = trip.totals(),trip.state.mora
    tower = spec['id']==TOWER
    moves = {m['id']:m for m in spec['moves']}
    actions = {(dx,jump):trip.lua.table(left=dx<0,right=dx>0,jump=jump)
               for dx in (-1,0,1) for jump in (False,True)}
    seen = {}
    for _ in range(60*55):
        movement,jump = steer(hero.x,boss.x,120),False
        cast = slot.cast
        if cast:
            id,tick = cast.move.id,cast.tick
            move = moves[id]
            starts = [move['windup']] if tower else sorted({lane.at for lane in cast.lanes.values()})
            opens = starts[-1]+move['active']
            if tower and id=='WDW01':
                movement = 0
                jump = starts[0]-12<=tick<opens
                if tick==starts[0]-12:
                    trip.act('jump')
            elif tower and not boss.exposed:
                movement = steer(hero.x,cast.right+28)
            elif not tower and not boss.exposed:
                left,middle,*_ = sorted(cast.lanes.values(),key=lambda lane:lane.left)
                movement = steer(hero.x,(left.right+middle.left)/2)

            row = seen.setdefault(id,{'active':[]})
            prefix,title = id.lower(),move['title']
            if tick==starts[0]-1 and 'warning' not in row:
                phase = trip.frame().fieldBoss
                assert phase.barrier==spec['barrier'] and not phase.exposed
                row['warning'] = dict(tick=tick,barrier=phase.barrier,playerHp=hero.hp)
                scenes.capture(trip,prefix+'-warning',title+'・予告',id,tick)
            if tick in starts and tick not in [a['tick'] for a in row['active']]:
                phase = trip.frame().fieldBoss
                index = starts.index(tick)+1
                lanes = [native(phase.lane)] if tower else [native(lane) for lane in phase.lanes.values() if lane.at==tick]
                assert phase.barrier==spec['barrier']
                if tower:
                    assert lanes[0]['active']
                row['active'].append(dict(tick=tick,lanes=lanes,playerX=hero.x,playerY=hero.y,
                                          playerHp=hero.hp))
                label = '発動' if len(starts)==1 else f'{index}本目が発動'
                scenes.capture(trip,f'{prefix}-active-{index}',title+'・'+label,id,tick)
            if tick==opens and 'recovery' not in row:
                phase = trip.frame().fieldBoss
                assert phase.exposed and phase.barrier==0 and phase.pose=='open'
                info = dict(tick=tick,barrier=phase.barrier,playerHp=hero.hp,
                            durationTicks=move['exposure' if tower else 'recovery'])
                if tower:
                    label = '排気口が開く・障壁停止'
                else:
                    label = '冷却中・回転輪が露出'
                    rotor = phase.weakpoint
                    assert rotor.radius==spec['rotorRadius'] and rotor.y==480-spec['rotorHeight']
                    shot = trip.lua.table(id=hero.id,key='normal',x=rotor.x,y=rotor.y,
                                          range=6,vertical=5,radial=True)
                    assert trip.core.damageFactor(trip.state,shot,boss,'physical')==spec['rotorFactor']
                    shot.y = 480
                    assert trip.core.damageFactor(trip.state,shot,boss,'physical')==1
                    info.update(rotor=native(rotor),rotorFactor=spec['rotorFactor'])
                row['recovery'] = info
                scenes.capture(trip,prefix+'-recovery',title+'の後・'+label,id,tick)
            if len(seen)==len(moves) and all('recovery' in move for move in seen.values()):
                break
        trip.tick(1,actions[movement,jump])
        assert hero.hp>0 and trip.state.returns==before[2]

    assert seen.keys()==moves.keys() and all('recovery' in row for row in seen.values())
    assert all(row['warning']['playerHp']==row['recovery']['playerHp'] for row in seen.values())
    assert boss.hp==spec['hp']
    if tower:
        low = seen['WDW01']['active'][0]
        assert low['lanes'][0]['left']<low['playerX']<low['lanes'][0]['right']
        assert low['playerY']<low['lanes'][0]['top']
        high = seen['WDW02']['active'][0]
        assert high['playerX']>high['lanes'][0]['right']+10
    else:
        split = seen['RK01']['active'][0]
        left,right = sorted(split['lanes'],key=lambda lane:lane['left'])
        assert left['right']+10 < split['playerX'] < right['left']-10
        assert [a['tick'] for a in seen['RK02']['active']]==[63,99,135]
        for step in seen['RK02']['active']:
            lane, = step['lanes']
            assert step['playerX']<lane['left']-10 or step['playerX']>lane['right']+10

    defeat(trip,slot,before[2],target=boss)
    kills,xp,returns = trip.totals()
    assert slot.phase=='respawn' and trip.state.endgame.bosses[spec['id']].clears==1
    assert kills==before[0]+1 and returns==before[2] and xp>before[1]
    assert trip.state.mora==mora+spec['mora']
    return dict(moves=seen,bossLevel=spec['level'],reward=dict(killXp=xp-before[1],mora=spec['mora']))


def build(save_root):
    engine = runtime()
    scenes = FieldBattleScenes(WORK,pose_directory='field-boss-packed/')
    specs = {spec['id']:spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    rows = {}

    def capture(trip, spec, route):
        arena = spec['node']
        checkpoint = trip.snapshot()
        restored = trip.core.restore(trip.lua.table_from(checkpoint,recursive=True),12).story.node
        assert restored==route[0]
        write(arena+'-ready.json',checkpoint)
        level = trip.state.progression.level
        if not trip.state.holdAllyFire:
            trip.act('hold_ally_fire')
        trip.cross(arena)
        result = fight(trip,arena,spec,scenes)
        direct = 'wdw02-recovery' if spec['id']==TOWER else 'rk02-active-2'
        rows[arena] = dict(route=[*route,arena],saveKey=arena,directScene=direct,
                           playerLevel=level,sourceSha256=trip.source,**result)
        print(spec['name'],len(scenes.views[arena]),'live scenes',flush=True)

    def tower(trip):
        trip.travel(WIND_STAIRS)
        lift = trip.travel(FLAGS)
        assert lift[-1]['mode']=='lift' and trip.actor.y==374
        capture(trip,specs[TOWER],[DORN,WIND_STAIRS,FLAGS])
        rows[specs[TOWER]['node']].update(entryRide='lift',lift=lift)

    def sifter(trip):
        assert trip.state.story.node==COURT
        capture(trip,specs[SIFTER],[DOCK,STEPS,COURT])

    def journey(index,level):
        trip = SurveyJourney((save_root/SOURCES[index]).resolve(),engine,select_traveler=True)
        assert trip.state.progression.level==level
        return trip

    dorn = journey(0,175)
    proof = windward(dorn,fight_tower=tower)
    assert [r['quest'] for r in proof['reports']]==list(WIND_QUESTS)
    assert dorn.state.endgame.bosses[TOWER].clears==1
    rows[specs[TOWER]['node']].update(restoredClears=1,progress=proof)

    ochka = journey(1,185)
    proof = ochkanatlan(ochka,fight_sifter=sifter)
    assert len(proof['reports'])==3 and proof['remainingVoyageSeconds']==40
    assert ochka.state.endgame.bosses[SIFTER].clears==1
    rows[specs[SIFTER]['node']].update(restoredClears=1,progress=proof)
    scenes.write()
    write('route.json',rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    build(parser.parse_args().save_root)
