"""Replay all twelve Night's Trial encounters at Lv112–120 on the standard runtime."""
from argparse import ArgumentParser
import json
from pathlib import Path

from experience import LEVELS, RUNTIME_EXP
from runtime import ROOT, runtime
from test_earned_nod_legend_phases import observe_moves
from test_earned_survey_itineraries import SurveyJourney, nodes, quests

HUB = 'natlan-hub'
STONES, LIGHTS, WALL = ('natlan-sulfurous-resonant-stones', 'natlan-witztli-three-echoes',
                       'natlan-ancient-excavation-wall')
GATE_QUESTS = {
    'legend-natlan_tlatzacuilotl': STONES, 'legend-natlan_ichcahuipilli': LIGHTS,
    'legend-natlan_atlatl': WALL,
}
LEVEL_SAVES = {
    112: ROOT/'work/atocpan-boss-scenes/iansan-complete.json',
    114: ROOT/'work/earned-natlan-port/lv115.json',
    116: ROOT/'work/earned-natlan-port/lv119.json',
    118: ROOT/'work/earned-natlan-port/lv119.json',
    120: ROOT/'work/earned-natlan-port/lv120.json',
}


def unlock(trip, quest):
    trip.act('story_accept:' + quest)
    row = quests[quest]
    if quest == STONES:
        node = row['target']
        trip.travel(node)
        trip.confirm_lock('sulfurous-totem-cave', '刻印板')
        resonance = nodes[node]['resonance']
        for index in resonance['order']:
            stone = resonance['stones'][index-1]
            trip.approach(stone['x'], stone.get('y',480), quest)
            trip.act('story_collect')
        assert trip.state.story.quests[quest].count == 1
    elif quest == LIGHTS:
        bank = row['target']
        trip.travel(bank)
        trip.confirm_lock('night-trial-ichcahuipilli', '三つの光')
        for path in row['paths']:
            first = path['steps'][0]
            trip.travel(first['node'])
            trip.approach(first['x'], first.get('y',480), quest)
            trip.act('story_collect')
            trip.travel(bank)
            assert trip.state.story.quests[quest].pathProgress[path['id']].count == 2
    else:
        for number, mark in enumerate(row['itinerary'], 1):
            trip.travel(mark['node'])
            if mark['kind']!='arrive':
                trip.mark(quest, number)
            assert trip.state.story.quests[quest].count==number


def defeat(trip, slot, returns, *, target=None):
    hero, boss = trip.actor, target if target is not None else slot.enemy
    for _ in range(60 * 180):
        if slot.phase == 'cleared' or (target is not None and target.hp <= 0):
            return
        dx = boss.x - hero.x
        turn = dx*hero.dir < 0
        walk = abs(dx)>72 or turn
        trip.tick(1,trip.lua.table(left=walk and dx<0,right=walk and dx>0,attack=abs(dx)<112 and not turn))
        assert hero.hp > 0 and trip.state.returns == returns
    raise AssertionError((boss.hp,trip.state.story.node))


def solo_boundaries(trip, spec, entrance, pillar, output):
    state = trip.state
    trip.act('swap')
    assert state.active == 2
    trip.approach(pillar['x'], pillar.get('y',480), spec['node'])
    assert trip.frame().storyNearbyPortal.travelerTrial
    ally_hp = state.actors[2].hp
    checkpoint = trip.snapshot()
    (output/'atlatl-pillar-save.json').write_text(json.dumps(checkpoint,ensure_ascii=False)+'\n','utf8')
    assert checkpoint['active'] == 2 and ally_hp > 0

    def enter():
        trip.cross(spec['node'])
        assert trip.frame().storyTravelerTrial and state.active == 1 and state.actors[2].hp == 0
        trip.act('swap')
        assert state.active == 1

    enter()
    saved = trip.snapshot()
    assert saved['active'] == 2 and saved['partyCombat']['companion']['hp'] == ally_hp
    reloaded = trip.core.restore(trip.lua.table_from(saved,recursive=True),12)
    assert reloaded.story.node == HUB and not reloaded.travelerTrial
    assert reloaded.active == 2 and reloaded.actors[2].hp == ally_hp
    trip.cross(entrance)
    assert state.active == 2 and state.actors[2].hp == ally_hp

    enter()
    before = trip.totals() + (state.mora,)
    hero = trip.actor
    slot = state.fieldSlots[spec['id']]
    hit_count = 0
    elapsed = state.t
    for _ in range(60 * 300):
        if state.story.node == entrance:
            break
        cast = slot.cast
        target = slot.enemy.x-80
        if cast:
            strike = next((w for w in cast.strikes.values() if cast.tick<w.step.after and not w.seen[1]),None)
            if strike:
                target = (strike.left+strike.right)/2
        previous_hp = hero.hp
        trip.tick(1,trip.lua.table(left=hero.x>target+8,right=hero.x<target-8))
        if hero.hp<previous_hp:
            hit_count += 1
    assert state.story.node == entrance and hit_count > 0
    assert state.active == 2 and state.actors[2].hp == ally_hp and not state.travelerTrial
    assert trip.actor.y == pillar.get('y',480) and state.storyNotice.startswith('夜魂の試練を中断')
    assert trip.totals() == (before[0],before[1],before[2]+1) and state.mora == before[3]
    assert state.endgame.bosses[spec['id']] is None
    enter()
    assert state.fieldSlots[spec['id']].enemy.hp == spec['hp']
    return dict(allyHp=ally_hp, activeOnReturn=2, hpLossEvents=hit_count,
                wipeSeconds=round(state.t-elapsed,2), returnedY=pillar.get('y',480), retryFullHp=True)


def replay(engine, spec, output, *, before_entry=None, capture=None):
    source = LEVEL_SAVES[spec['level']]
    trip = SurveyJourney(source,engine,select_traveler=True)
    state = trip.state
    initial_level = state.progression.level
    assert spec['level'] <= initial_level <= spec['level']+3
    trip.warp(HUB)
    gear = dict(attack=trip.actor.atk,maxHp=trip.actor.maxhp)
    if not state.holdAllyFire:
        trip.act('hold_ally_fire')
    quest = GATE_QUESTS.get(spec['id'])
    if quest:
        unlock(trip, quest)
    arena = spec['node']
    entrance = spec['entryThrough'][-1]
    trip.travel(entrance)
    guide = trip.guide(arena)
    assert guide['status']=='ready' and guide['stops'][-1]['mode']=='night'
    pillar = next(e for e in nodes[entrance]['exits'] if e['to']==arena)
    if before_entry:
        before_entry(trip, entrance)
    if nodes[arena].get('travelerTrial'):
        solo = solo_boundaries(trip, spec, entrance, pillar, output)
    else:
        solo = None
        trip.cross(arena)
        assert not trip.frame().storyTravelerTrial and state.actors[2].hp > 0
    returns = state.returns
    before = trip.totals() + (state.mora,)
    slot = state.fieldSlots[spec['id']]
    attacks = observe_moves(trip, slot, spec, capture)
    defeat(trip, slot, returns)
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp']*RUNTIME_EXP['roles']['field_boss']+.5)
    assert trip.totals() == (before[0]+1,before[1]+xp,returns) and state.mora == before[3]+spec['mora']
    assert trip.frame().storyNearbyPortal is None or trip.frame().storyNearbyPortal.nightTotem=='return'
    trip.cross(entrance)
    if solo:
        assert state.active==2 and state.actors[2].hp==solo['allyHp']
    trip.warp(HUB)
    if quest:
        trip.report(quest)
    trip.restore()
    assert trip.state.endgame.bosses[spec['id']].clears == 1
    if quest:
        assert trip.state.story.quests[quest].status == 'complete'
    if quest==WALL:
        assert trip.core.canEquipWeapon(trip.state,'traveler','SW06')
    print(spec['name'],initial_level,list(attacks), 'clear, reward and restore',flush=True)
    return dict(name=spec['name'],source=source.relative_to(ROOT).as_posix(),sourceSha256=trip.source,
                playerLevel=initial_level,bossLevel=spec['level'],equipment=gear,entrance=entrance,
                solo=solo,moves=attacks,xp=xp,mora=spec['mora'],savedClears=1,reports=trip.reports)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--only',nargs='+',help='Filter by exact encounter ID')
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    bosses = json.loads((ROOT/'content/field-boss-spawns.json').read_bytes())['fieldBosses']
    trials = [b for b in bosses if any(e.get('nightTotem')=='return' for e in nodes[b['node']]['exits'])]
    assert len(trials) == 12
    engine = runtime()
    data = {b['id']:replay(engine,b,args.output_dir) for b in trials if not args.only or b['id'] in args.only}
    assert data and (not args.only or data.keys()==set(args.only))
    (args.output_dir/'earned-night-trial-combat.json').write_text(
        json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
