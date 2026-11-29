"""Capture the ice vault and Dragonspine battles from earned quest routes."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_windward_sifter_scenes import steer
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_highland_quests import dragonspine
from test_earned_night_trial_combat import defeat
from test_earned_survey_itineraries import SurveyJourney
from test_earned_terrain_quests import novo

WORK = ROOT/'work/crawler-hare-scenes'
CRAWLER,HARE = 'original-ice-crawler','original-rime-hare'
SOURCES = ('earned-aurora-cap/lv200-save.json','earned-inazuma-sumeru/boat-ready.json')


def write(name,data):
    (WORK/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')


def fight(trip,spec,scenes):
    arena = spec['node']
    slot,hero = trip.state.fieldSlots[spec['id']],trip.actor
    boss = slot.enemy
    assert boss.hp==spec['hp'] and not trip.state.endgame.bosses[spec['id']]
    trip.approach(boss.x-126,480,arena)
    prior,mora = trip.totals(),trip.state.mora
    moves = {move['id']:move for move in spec['moves']}
    crawler = spec['id']==CRAWLER
    probe = trip.lua.table(id=hero.id,key='normal')
    controls = {(dx,jump):trip.lua.table(left=dx<0,right=dx>0,jump=jump)
                for dx in (-1,0,1) for jump in (False,True)}
    seen = {}
    for _ in range(60*55):
        movement,jump = steer(hero.x,boss.x,125),False
        cast = slot.cast
        if cast:
            id,tick = cast.move.id,cast.tick
            move = moves[id]
            lanes = [(move['windup'],cast)] if crawler else [(lane.at,lane) for lane in cast.lanes.values()]
            starts = sorted({at for at,_ in lanes})
            opens = starts[-1]+move['active']
            if tick<opens:
                if id=='IC01':
                    movement = 0
                elif crawler:
                    movement = steer(hero.x,cast.right+29)
                elif id=='RH01':
                    _,lane = lanes[0]
                    back = boss.x-57 if (lane.left+lane.right)/2>boss.x else boss.x+57
                    movement = steer(hero.x,back)
                else:
                    movement = steer(hero.x,boss.x)
                if id in ('IC01','RH01'):
                    jump = starts[0]-12<=tick
                    if tick==starts[0]-12:
                        trip.act('jump')

            row = seen.setdefault(id,{'active':[]})
            key,title = id.lower(),move['title']
            if tick==starts[0]-1 and 'warning' not in row:
                phase = trip.frame().fieldBoss
                assert phase.barrier==spec['barrier']
                factor = trip.core.damageFactor(trip.state,probe,boss,'physical')
                row['warning'] = dict(tick=tick,barrier=phase.barrier,playerHp=hero.hp,damageFactor=factor)
                scenes.capture(trip,key+'-warning',title+'・予告',id,tick)
            if tick in starts and all(p['tick']!=tick for p in row['active']):
                index = starts.index(tick)+1
                ranges = [dict(left=lane.left,right=lane.right,top=lane.top) for at,lane in lanes if at==tick]
                if crawler:
                    assert trip.frame().fieldBoss.lane.active
                row['active'].append(dict(tick=tick,lanes=ranges,playerX=hero.x,playerY=hero.y))
                phase = '発動' if len(starts)==1 else f'{index}拍目の発動'
                scenes.capture(trip,f'{key}-active-{index}',title+'・'+phase,id,tick)
            if tick==opens and 'recovery' not in row:
                phase = trip.frame().fieldBoss
                assert phase.barrier==0 and (phase.exposed if crawler else phase.recovering)
                factor = trip.core.damageFactor(trip.state,probe,boss,'physical')
                assert factor==spec['recoveryFactor']
                row['recovery'] = dict(tick=tick,barrier=phase.barrier,durationTicks=move['recovery'],
                                       playerHp=hero.hp,damageFactor=factor)
                text = '甲殻が開く・反撃' if crawler else '足が止まる・反撃'
                scenes.capture(trip,key+'-recovery',title+'の後・'+text,id,tick)
            if len(seen)==len(moves) and all('recovery' in record for record in seen.values()):
                break
        trip.tick(1,controls[movement,jump])
        assert hero.hp>0 and trip.state.returns==prior[2]

    assert seen.keys()==moves.keys() and all('recovery' in row for row in seen.values())
    assert all(row['warning']['playerHp']==row['recovery']['playerHp'] for row in seen.values()), (arena,seen)
    assert boss.hp==spec['hp']
    if crawler:
        jump = seen['IC01']['active'][0]
        lane, = jump['lanes']
        assert lane['left'] < jump['playerX'] < lane['right'] and jump['playerY']<lane['top']
        column = seen['IC02']['active'][0]
        assert column['playerX']>column['lanes'][0]['right']+10
    else:
        jump = seen['RH01']['active'][0]
        lane, = jump['lanes']
        assert jump['playerY'] < lane['top']
        assert [a['tick'] for a in seen['RH02']['active']]==[57,92]
        for frame in seen['RH02']['active']:
            lane, = frame['lanes']
            assert frame['playerX']<lane['left']-10 or frame['playerX']>lane['right']+10

    defeat(trip,slot,prior[2],target=boss)
    kills,xp,returns = trip.totals()
    assert slot.phase=='respawn' and trip.state.endgame.bosses[spec['id']].clears==1
    assert kills==prior[0]+1 and returns==prior[2] and xp>prior[1]
    assert trip.state.mora==mora+spec['mora']
    return dict(moves=seen,bossLevel=spec['level'],reward=dict(killXp=xp-prior[1],mora=spec['mora']))


def build(save_root):
    engine = runtime()
    scenes = FieldBattleScenes(WORK,pose_directory='field-boss-packed/')
    specs = {spec['id']:spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    rows = {}

    def capture(trip,spec,route,direct):
        arena = spec['node']
        checkpoint = trip.snapshot()
        restored = trip.core.restore(trip.lua.table_from(checkpoint,recursive=True),12).story.node
        assert restored==route[0]
        write(arena+'-ready.json',checkpoint)
        if not trip.state.holdAllyFire:
            trip.act('hold_ally_fire')
        level = trip.state.progression.level
        trip.cross(arena)
        result = fight(trip,spec,scenes)
        rows[arena] = dict(route=[*route,arena],saveKey=arena,directScene=direct,playerLevel=level,
                           sourceSha256=trip.source,**result)
        print(spec['name'],len(scenes.views[arena]),'live scenes',flush=True)

    def crawler(trip):
        assert trip.state.story.node=='novo-drift-passage'
        capture(trip,specs[CRAWLER],['novokichev-camp','novo-frozen-works','novo-drift-passage'],'ic02-recovery')

    def hare(trip):
        assert trip.state.story.node=='spine-shelter'
        capture(trip,specs[HARE],['spine-shelter'],'rh02-active-2')

    cases = ((CRAWLER,200,novo,{'fight_crawler':crawler}),
             (HARE,60,dragonspine,{'fight_hare':hare}))
    for (id,level,replay,callbacks),source in zip(cases,SOURCES,strict=True):
        trip = SurveyJourney((save_root/source).resolve(),engine,select_traveler=True)
        assert trip.state.progression.level==level
        proof = replay(trip,**callbacks)
        assert len(proof['restoredReports'])==3 and trip.state.endgame.bosses[id].clears==1
        rows[specs[id]['node']].update(restoredClears=1,progress=proof)
    scenes.write()
    write('route.json',rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root',type=Path,default=ROOT/'work')
    build(parser.parse_args().save_root)
