"""Record how the Chenyu rock and Enkanomiya stone slab interrupt floor attacks."""
from argparse import ArgumentParser
import json
from pathlib import Path

from build_windward_sifter_scenes import steer
from field_battle_scenes import ROOT, FieldBattleScenes, read
from runtime import native, runtime
from test_earned_highland_quests import chenyu
from test_earned_survey_itineraries import SurveyJourney
from test_earned_terrain_quests import enkanomiya

WORK = ROOT/'work/boulder-plate-scenes'


def write(filename, data):
    (WORK/filename).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', 'utf8')


def fight(trip, spec, scenes):
    arena = spec['node']
    slot, hero = trip.state.fieldSlots[spec['id']], trip.actor
    boss = slot.enemy
    assert boss.hp == spec['hp'] and not trip.state.endgame.bosses[spec['id']]
    cover = next(platform for platform in scenes.nodes[arena]['platforms'] if platform.get('cover'))
    cover_face = cover['x'] + cover['w']
    shelter = cover_face - 45
    trip.approach(shelter, 480, arena)
    prior, mora = trip.totals(), trip.state.mora
    probe = trip.lua.table(id=hero.id, key='normal')
    controls = {(dx, jump): trip.lua.table(left=dx<0, right=dx>0, jump=jump)
                for dx in (-1, 0, 1) for jump in (False, True)}
    strike = trip.lua.table(attack=True)
    plate = spec['id'] == 'original-plate-tail'
    moves = {move['id']: move for move in spec['moves']}
    seen = {}
    for _ in range(60*130):
        if boss.hp <= 0:
            break
        ready = len(seen) == len(moves) and all('recovery' in record for record in seen.values())
        shelter_needed = not seen or 'recovery' not in next(iter(seen.values()))
        movement = steer(hero.x, shelter if shelter_needed else boss.x+75)
        jump, attack = False, False
        cast = slot.cast
        if ready and (not cast or boss.exposed):
            dx = boss.x-hero.x
            if abs(dx) <= 84 and dx*hero.dir > 0:
                attack = True
            else:
                movement = steer(hero.x, boss.x if dx*hero.dir<0 else boss.x+(52 if plate else -52))
        if cast:
            id, tick = cast.move.id, cast.tick
            move = moves[id]
            start = move['windup']
            opens = start + move['active']
            stopped_charge = id == 'PT01'
            row = seen.setdefault(id, {})
            key, title = id.lower(), move['title']
            if tick < opens and (id == 'TB01' or stopped_charge):
                if not ready:
                    safe_x = shelter
                elif stopped_charge:
                    safe_x = cast.right+32 if cast.finish < cast.origin else cast.left-32
                else:
                    safe_x = cast.right+32 if boss.facing < 0 else cast.left-32
                movement = steer(hero.x, max(35, min(spec['arenaMax']-15, safe_x)))
            elif not ready and stopped_charge and tick < opens+move['recovery']:
                movement = steer(hero.x, shelter)
            elif id == 'TB02' and tick < opens:
                movement = steer(hero.x, (cast.left+cast.right)/2+65)
                jump = tick >= start-12
                if tick == start-12:
                    trip.act('jump')
            elif id == 'PT02' and tick < opens:
                movement = steer(hero.x, cast.right+32)

            if tick == start-1 and 'warning' not in row:
                phase = trip.frame().fieldBoss
                assert phase.barrier == spec['barrier'] and not phase.lane.active
                row['warning'] = dict(tick=tick, left=cast.left, right=cast.right, playerHp=hero.hp)
                if id in ('TB01', 'PT01'):
                    assert native(phase.cover)[0]['x'] == cover['x']
                    assert cast.left == cover_face and hero.x < cover_face-15
                    if stopped_charge:
                        assert cast.stopped and cast.finish-move['radius'] == cover_face
                scenes.capture(trip, key+'-warning', title+'・予告', id, tick)
            if tick == start+(14 if stopped_charge else 0) and 'active' not in row:
                lane = trip.frame().fieldBoss.lane
                assert lane.active
                row['active'] = dict(tick=tick, playerX=hero.x, playerY=hero.y,
                                     left=lane.hitLeft or lane.left, right=lane.hitRight or lane.right,
                                     top=lane.top, bossX=boss.x)
                if stopped_charge:
                    assert cast.finish < boss.x < cast.origin and lane.hitLeft < boss.x < lane.hitRight
                if id == 'TB02':
                    assert lane.left < hero.x < lane.right and hero.y < lane.top
                if id == 'PT02':
                    assert hero.x > lane.right+10
                scenes.capture(trip, key+'-active', title+'・発動', id, tick)
            if tick == opens and 'recovery' not in row:
                phase = trip.frame().fieldBoss
                assert phase.exposed and phase.barrier == 0 and hero.hp == row['warning']['playerHp']
                factor = trip.core.damageFactor(trip.state, probe, boss, 'physical')
                assert factor == spec['recoveryFactor']
                duration = move['recovery']
                if stopped_charge:
                    assert phase.stopped and boss.x == cast.finish
                    duration += spec['rockRecovery']
                row['recovery'] = dict(tick=tick, damageFactor=factor, durationTicks=duration,
                                       baseDurationTicks=move['recovery'], playerHp=hero.hp)
                label = '岩で止まる・反撃' if stopped_charge else '動きが止まる・反撃'
                scenes.capture(trip, key+'-recovery', title+'の後・'+label, id, tick)
            if stopped_charge and tick == opens+move['recovery'] and 'extra' not in row:
                assert trip.frame().fieldBoss.stopped and boss.exposed
                row['extra'] = dict(tick=tick, remainingTicks=spec['rockRecovery'])
                scenes.capture(trip, key+'-extra', '岩で延びた反撃時間', id, tick)

        trip.tick(1, strike if attack else controls[movement, jump])
        assert hero.hp > 0 and trip.state.returns == prior[2], (arena, boss.hp, hero.x, native(trip.state.events)[-4:])

    assert seen.keys() == moves.keys() and all('recovery' in row for row in seen.values()), (arena, seen)
    assert boss.hp <= 0, (arena, boss.hp, hero.hp)
    kills, xp, returns = trip.totals()
    assert slot.phase == 'respawn' and trip.state.endgame.bosses[spec['id']].clears == 1
    assert kills == prior[0]+1 and returns == prior[2] and xp > prior[1]
    assert trip.state.mora == mora+spec['mora']
    return dict(moves=seen, cover=cover, bossLevel=spec['level'], reward=dict(killXp=xp-prior[1], mora=spec['mora']))


def build(save_root):
    engine = runtime()
    scenes = FieldBattleScenes(WORK, pose_directory='field-boss-packed/')
    specs = {spec['id']:spec for spec in read('content/field-boss-spawns.json')['fieldBosses']}
    rows = {}

    def capture(trip, arena_boss, hub, direct):
        spec = specs[arena_boss]
        arena = spec['node']
        checkpoint = trip.snapshot()
        current = trip.state
        try:
            trip.state = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12)
            path = trip.guide(arena)
            assert path['status'] == 'ready'
            route = [trip.state.story.node, *(step['id'] for step in path['stops'])]
        finally:
            trip.state = current
        assert route[-2:] == [hub, arena]
        write(arena+'-ready.json', checkpoint)
        if not trip.state.holdAllyFire:
            trip.act('hold_ally_fire')
        level = trip.state.progression.level
        trip.cross(arena)
        result = fight(trip, spec, scenes)
        rows[arena] = dict(route=route, saveKey=arena, directScene=direct, playerLevel=level,
                           sourceSha256=trip.source, **result)
        print(spec['name'], len(scenes.views[arena]), 'live scenes', route, flush=True)

    cases = (
        ('original-tea-boulder', 'chenyu-tea-pavilion', 'tb01-active', chenyu, 'fight_boulder',
         'fontaine-fresh-route/natlan-ready-save.json', 100),
        ('original-plate-tail', 'enkan-route-gallery', 'pt01-extra', enkanomiya, 'fight_plate',
         'atocpan-boss-scenes/iansan-complete.json', 112),
    )
    for id, hub, direct, replay, callback, source, level in cases:
        trip = SurveyJourney((save_root/source).resolve(), engine, select_traveler=True)
        assert trip.state.progression.level == level
        proof = replay(trip, **{callback: lambda trip: capture(trip, id, hub, direct)})
        assert len(proof['restoredReports']) == 3 and trip.state.endgame.bosses[id].clears == 1
        rows[specs[id]['node']].update(restoredClears=1, progress=proof)
    scenes.write()
    write('route.json', rows)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-root', type=Path, default=ROOT/'work')
    build(parser.parse_args().save_root)
