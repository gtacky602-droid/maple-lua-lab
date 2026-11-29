"""Capture the two ruin guardians while replaying their traversal and reward quests."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_windward_sifter_scenes import steer
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import runtime
from test_earned_night_trial_combat import defeat
from test_earned_survey_itineraries import SurveyJourney
from test_earned_terrain_quests import bygone, tunigi

WORK = ROOT/'work/tunigi-bygone-scenes'


def write(file, data):
    (WORK/file).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', 'utf8')


def record_guardian(trip, spec, scenes):
    arena = spec['node']
    slot, hero = trip.state.fieldSlots[spec['id']], trip.actor
    boss = slot.enemy
    assert boss.hp == spec['hp'] and not trip.state.endgame.bosses[spec['id']]
    assert slot.cast is None
    before, mora = trip.totals(), trip.state.mora
    probe = trip.lua.table(id=hero.id, key='normal')
    controls = {(dx, jump): trip.lua.table(left=dx<0, right=dx>0, jump=jump)
                for dx in (-1, 0, 1) for jump in (False, True)}
    moves = {move['id']: move for move in spec['moves']}
    seen = {}
    for _ in range(60*40):
        direction, jump = steer(hero.x, boss.x-95), False
        cast = slot.cast
        if cast:
            id, tick = cast.move.id, cast.tick
            move = moves[id]
            zones = list(cast.zones.values())
            first = zones[0]
            key, title = id.lower(), move['title']
            row = seen.setdefault(id, {'active': []})
            traveling = bool(move.get('travel'))
            if traveling and tick<cast.ends:
                direction = steer(hero.x, (cast.origin+cast.destination)/2)
                jump = tick>=first.first-10
                if tick==first.first-10:
                    trip.act('jump')
            elif tick < cast.ends:
                between = len(zones)==2 and tick>=first.first+move['active']
                if between:
                    direction = steer(hero.x, boss.x)
                elif move.get('aimAtTarget'):
                    direction = steer(hero.x, first.right+32)
                else:
                    target = (first.left+first.right)/2
                    direction = steer(hero.x, target)
                    if len(zones)==2:
                        direction = steer(hero.x, first.right-36 if first.right<boss.x else first.left+36)
                    jump = tick>=first.first-12
                    if tick == first.first-12:
                        trip.act('jump')
            sample_tick = first.first+12
            sample_travel = traveling and tick==sample_tick and 'midpoint' not in row.get('travel', {})
            active_start = any(tick==z.first for z in zones)
            phase = trip.frame().fieldBoss if tick in (first.first-1,cast.ends) or active_start or sample_travel else None
            if tick==first.first-1 and 'warning' not in row:
                assert not phase.recovering and not any(z.active for z in phase.zones.values())
                row['warning'] = dict(tick=tick, playerHp=hero.hp, zones=[
                    dict(left=z.left,right=z.right,top=z.top,first=z.first) for z in zones])
                scenes.capture(trip, key+'-warning', title+'・予告', id, tick)
            for index, zone in enumerate(zones, 1):
                if tick!=zone.first or len(row['active'])>=index:
                    continue
                assert phase.zones[index].active
                bounds = row['warning']['zones'][index-1]
                assert (zone.left,zone.right,zone.top)==(bounds['left'],bounds['right'],bounds['top'])
                if traveling:
                    live = phase.zones[index]
                    assert live.hitLeft<=boss.x<=live.hitRight and boss.x!=cast.origin
                    row['travel'] = dict(origin=cast.origin, destination=cast.destination, firstX=boss.x,
                                         firstLeft=live.hitLeft, firstRight=live.hitRight)
                elif move.get('aimAtTarget'):
                    assert hero.x>zone.right+12
                elif index==1:
                    assert zone.left<hero.x<zone.right and hero.y<zone.top
                else:
                    assert min(first.right,zone.right)+12 < hero.x < max(first.left,zone.left)-12
                row['active'].append(dict(tick=tick, playerX=hero.x, playerY=hero.y, **bounds))
                label = f'{index}拍目の発動' if len(zones)>1 else '発動'
                scenes.capture(trip, f'{key}-active-{index}', title+'・'+label, id, tick)
            if sample_travel:
                live = phase.zones[1]
                assert live.left==first.left and live.right==first.right
                assert live.hitLeft<hero.x<live.hitRight and hero.y<live.top
                assert live.hitLeft!=row['travel']['firstLeft']
                row['travel']['midpoint'] = dict(tick=tick,bossX=boss.x,left=live.hitLeft,right=live.hitRight,
                                                 playerX=hero.x,playerY=hero.y,top=live.top)
                scenes.capture(trip, key+'-travel', title+'・荷台と移る攻撃範囲', id, tick)
            if tick==cast.ends and 'recovery' not in row:
                assert phase.recovering and hero.hp==row['warning']['playerHp']
                if traveling:
                    assert boss.x==cast.destination and 'midpoint' in row['travel']
                factor = trip.core.damageFactor(trip.state, probe, boss, 'physical')
                assert factor==spec['recoveryFactor']
                row['recovery'] = dict(tick=tick, durationTicks=move['recovery'],
                                       playerHp=hero.hp, damageFactor=factor)
                scenes.capture(trip, key+'-recovery', title+'の後・反撃', id, tick)
            if len(seen)==len(moves) and all('recovery' in record for record in seen.values()):
                break
        trip.tick(1, controls[direction,jump])
        assert hero.hp>0 and trip.state.returns==before[2]

    assert seen.keys()==moves.keys() and all('recovery' in row for row in seen.values()), (arena, seen)
    assert boss.hp==spec['hp']
    defeat(trip, slot, before[2], target=boss)
    assert slot.phase=='respawn' and trip.state.endgame.bosses[spec['id']].clears==1
    assert trip.totals()==(before[0]+1,before[1],before[2]) and trip.state.mora==mora
    return dict(moves=seen, bossLevel=spec['level'], payout='quest-report',
                killReward=dict(xp=0,mora=0))


def build(save_root):
    engine = runtime()
    scenes = FieldBattleScenes(WORK, pose_directory='field-boss-packed/')
    specs = {row['id']:row for row in read('content/field-boss-spawns.json')['fieldBosses']}
    rows = {}

    def capture(trip, spec, direct):
        arena = spec['node']
        checkpoint = trip.snapshot()
        previous = trip.state
        try:
            trip.state = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12)
            view = trip.guide(arena)
            assert view['status']=='ready', view
            route = [trip.state.story.node, *(leg['id'] for leg in view['stops'])]
        finally:
            trip.state = previous
        assert route[-1]==arena
        write(arena+'-ready.json', checkpoint)
        if not trip.state.holdAllyFire:
            trip.act('hold_ally_fire')
        level = trip.state.progression.level
        trip.travel(arena)
        outcome = record_guardian(trip, spec, scenes)
        rows[arena] = dict(route=route, saveKey=arena, directScene=direct, playerLevel=level,
                           sourceSha256=trip.source, **outcome)
        print(spec['name'], len(scenes.views[arena]), 'live scenes', route, flush=True)

    cases = (
        ('original-wind-ring', 'wr02-active-1', tunigi, 'fight_ring',
         'earned-local-legend-phases-20261129/legend-nod_sigurd-entry-save.json', 133),
        ('original-bellgate', 'bg01-active-2', bygone, 'fight_bell',
         'snez-fresh-route/aurora-ready-save.json', 160),
    )
    for id, direct, replay, callback, source, level in cases:
        trip = SurveyJourney((save_root/source).resolve(), engine, select_traveler=True)
        assert trip.state.progression.level==level
        spec = specs[id]
        proof = replay(trip, **{callback: lambda trip: capture(trip, spec, direct)})
        assert len(proof['restoredReports'])==3 and trip.state.endgame.bosses[id].clears==1
        rows[spec['node']].update(progress=proof, restoredClears=1)
    scenes.write()
    write('route.json', rows)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root', type=Path, default=ROOT/'work')
    build(parser.parse_args().save_root)
