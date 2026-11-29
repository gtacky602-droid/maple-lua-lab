"""Play three Nod-Krai legends at entry level with saves earned on the campaign route."""
from argparse import ArgumentParser
import json
from pathlib import Path

from experience import LEVELS, RUNTIME_EXP
from runtime import ROOT, native, runtime
from test_coop_local import expand_rectangles
from test_earned_survey_itineraries import SurveyJourney, quests


CASES = (
    ('legend-nod_sigurd', 'nod-bonemos-offerings', 133, '供え物'),
    ('legend-nod_crab_tsar', 'nod-hiisi-palace-mirrors', 136, '二つ'),
    ('legend-nod_raskolnikov', 'nod-bureau-lift-check', 140, '操作盤'),
)


def packed_scene(trip):
    counts = {}
    for profile in ('legacy', 'h48c32', 'h32c16'):
        plain = native(trip.core.frame(trip.state, 'rect', profile))
        trip.state.packRectArt = True
        try:
            packed = native(trip.core.frame(trip.state, 'rect', profile))
        finally:
            trip.state.packRectArt = None
        boss_draws = packed['draws'][:packed['fieldBoss']['drawCount']]
        assert any(d['kind'] == 'rect_runs' for d in boss_draws)
        assert list(expand_rectangles(packed)) == plain['draws']
        counts[profile] = dict(bossRectangles=plain['fieldBoss']['drawCount'],
                               packedBossCommands=packed['fieldBoss']['drawCount'])
    return counts


def observe_moves(trip, slot, spec, capture=None, *, approach=True):
    target = slot.enemy
    hero = trip.actor
    returns = trip.state.returns
    seen = {}
    sampled = set()
    if approach:
        trip.approach(target.x - 150, target.y, spec['node'])

    for _ in range(60 * 80):
        cast = slot.cast
        if cast and cast.move.id not in seen:
            view = native(trip.frame().fieldBoss)
            assert view['legendCue']['next']['number'] == 1
            assert view['legendCue']['total'] == len(cast.strikes)
            seen[cast.move.id] = {'starts': [], 'warnings': [], 'recovery': False}
        if cast:
            if capture:
                capture(trip, cast)
            entry = seen[cast.move.id]
            for i, strike in enumerate(cast.strikes.values(), 1):
                first, after = strike.step.first, strike.step.after
                if cast.tick in (first - 1, first, after):
                    view = native(trip.frame().fieldBoss)
                    cue = view.get('legendCue', {})
                    if cast.tick == first - 1:
                        assert cue['next'] == {'number': i, 'remaining': 1}
                        entry['warnings'].append(i)
                    elif cast.tick == first:
                        assert cue['active'] == i
                        warning = next(w for w in view['warnings'] if w['number'] == i)
                        assert warning['left'] <= warning['activeLeft'] <= warning['activeRight'] <= warning['right']
                        entry['starts'].append(i)
                    elif i == len(cast.strikes):
                        assert not cue and view['label'] == '体勢を戻す間に反撃'
                        entry['recovery'] = True
                if cast.tick == first and i == len(cast.strikes) and cast.move.id not in sampled:
                    entry['draws'] = packed_scene(trip)
                    sampled.add(cast.move.id)
        if len(seen) == len(spec['moves']) and all(row['recovery'] for row in seen.values()):
            break
        # Keep the player close enough to see the attack rotation and jump over low waves.
        dx = target.x - hero.x
        jump = False
        if cast:
            jump = any(strike.step.height <= 85 and cast.tick == strike.step.first - 10
                       for strike in cast.strikes.values())
        trip.tick(1, trip.lua.table(left=dx < -215, right=dx > 215, jump=jump))
        assert hero.hp > 0 and trip.state.returns == returns

    assert set(seen) == {move['id'] for move in spec['moves']}
    for move in spec['moves']:
        row = seen[move['id']]
        assert row['recovery'] and row['warnings'] == row['starts'] == list(range(1, len(move['steps'])+1))
    return seen


def replay(source, engine, spec, quest, lock_text, output):
    trip = SurveyJourney(source.resolve(), engine, select_traveler=True)
    state = trip.state
    level = state.progression.level
    assert spec['level'] <= level <= spec['level'] + 1 and not state.story.quests[quest]
    hub = quests[quest]['hub']
    trip.warp(hub)
    trip.act('story_accept:' + quest)
    approach, = spec['entryThrough']
    route = trip.travel(approach)
    guide = trip.guide(spec['node'])
    assert guide['status'] == 'blocked' and lock_text in guide['reason']
    for index, mark in enumerate(quests[quest]['itinerary'], 1):
        trip.approach(mark['x'], mark.get('y', 480), quest)
        for _ in range(mark.get('reflect', {}).get('align', 1)):
            trip.act('story_collect')
        assert state.story.quests[quest].count == index
    if not state.holdAllyFire:
        trip.act('hold_ally_fire')
    (output/f"{spec['id']}-entry-save.json").write_text(
        json.dumps(trip.snapshot(), ensure_ascii=False)+'\n', 'utf8')
    entrance = trip.travel(spec['node'])
    slot = state.fieldSlots[spec['id']]
    encounter_before = trip.totals() + (state.mora,)
    other_gear = [i for i in trip.snapshot()['inventory']['items'] if i['owner']]
    seen = observe_moves(trip, slot, spec)

    hero, enemy = trip.actor, slot.enemy
    for _ in range(60 * 180):
        if slot.phase == 'cleared':
            break
        dx = enemy.x - hero.x
        turn = dx * hero.dir < 0
        walk = abs(dx) > 70 or turn
        trip.tick(1, trip.lua.table(left=walk and dx<0, right=walk and dx>0, attack=abs(dx)<112 and not turn))
        assert hero.hp > 0 and state.returns == encounter_before[2]
    assert slot.phase == 'cleared'
    xp = int(LEVELS[spec['level']-1]['normal_enemy_base_exp'] * RUNTIME_EXP['roles']['field_boss'] + .5)
    assert trip.totals() == (encounter_before[0]+1, encounter_before[1]+xp, encounter_before[2])
    assert state.mora == encounter_before[3]+spec['mora']
    assert state.endgame.bosses[spec['id']].clears == 1
    trip.travel(approach)
    trip.warp(hub)
    trip.report(quest)
    trip.restore()
    restored = trip.snapshot()
    assert restored['endgame']['bosses'][spec['id']]['clears'] == 1
    assert restored['story']['quests'][quest]['status'] == 'complete'
    assert [i for i in restored['inventory']['items'] if i['owner']] == other_gear
    print(spec['name'], level, list(seen), 'clear and report restored', flush=True)
    return dict(sourceSha256=trip.source, level=level, bossLevel=spec['level'], name=spec['name'],
                approachLegs=len(route), entryMode=entrance[-1]['mode'], moves=seen,
                reward=dict(xp=xp, mora=spec['mora']), report=trip.reports[-1], restoredClears=1)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save-dir', type=Path, default=ROOT/'work/earned-nod-snow-border')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    specs = {s['id']: s for s in json.loads((ROOT/'content/field-boss-spawns.json').read_bytes())['fieldBosses']}
    engine = runtime()
    result = {id: replay(args.save_dir/f'hunt-lv{lv}.json', engine, specs[id], quest, lock_text, args.output_dir)
              for id, quest, lv, lock_text in CASES}
    (args.output_dir/'nod-legend-phases.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2)+'\n', 'utf8')
