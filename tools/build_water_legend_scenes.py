"""Capture Fontaine's nine water legends while replaying the earned swim routes."""
from argparse import ArgumentParser
import json
from pathlib import Path

from field_battle_scenes import ROOT, FieldBattleScenes, draw_layer, read
from runtime import runtime
from test_earned_water_legend_phases import HUB, replay

WORK = ROOT / 'work/water-legend-scenes'


def bubble_visible(trip, x, y):
    draws, _ = draw_layer(trip, 'sprite', 'legacy', False)
    camera_x = x - trip.state.camera
    if not (25 < camera_x < 935 and 25 < y < 515):
        return False
    for draw in draws:
        if draw['kind'] != 'boss_sprite':
            continue
        left = draw['x'] - draw['w'] * draw.get('anchorX', .5)
        if draw['flip']:
            left = 2 * draw['x'] - left - draw['w']
        top = draw['y'] - draw['h'] * draw.get('anchorY', 1)
        if left-18 <= camera_x <= left+draw['w']+18 and top-18 <= y <= top+draw['h']+18:
            return False
    return True


def capture_attack(scenes, spec, trip, slot, cast):
    arena, move, tick = spec['node'], cast.move, cast.tick
    prefix = move.id.lower()
    strikes = list(cast.strikes.values())
    views = scenes.views[arena]
    skill = spec['swimPlayer']

    def record(key, label):
        scenes.capture(trip, key, label, move.id, tick)

    def stage(key, label):
        record(prefix+'-'+key, move.title+' ／ '+label)

    if tick == 1:
        stage('warning', '予告')

    begins = [(i, strike) for i, strike in enumerate(strikes, 1)
              if tick == strike.first and not strike.reflection and not cast.revealedUntil]
    if len(begins) > 1:
        stage('simultaneous', '上下同時に発動')
    elif begins:
        index, _ = begins[0]
        stage(f'active-{index}', '発動' if len(strikes) == 1 else f'{index}段目の発動')
    if tick >= cast.lastActive and not cast.revealedUntil and not slot.enemy.waterGuard:
        stage('recovery', '反撃の隙')

    if spec.get('dashArena') and 'dash' not in views:
        if any(strike.dash and strike.first+8 == tick for strike in strikes):
            record('dash', '横への突進中・上下へ')
    if 'sonar' in skill:
        if slot.enemy.underground and prefix+'-hidden' not in views:
            assert move.veil and tick < move.veil.first+24
            stage('hidden', '潜伏中・波紋の方を向いてK')
        if cast.revealedUntil and prefix+'-revealed' not in views:
            assert not slot.enemy.underground
            stage('revealed', '探知で姿を現した・Jで反撃')
    if 'counter' in skill:
        if 'guard' not in views and (trip.actor.swimGuardUntil or 0) > trip.state.t:
            record('guard', 'Kで波を受け止める構え')
        if 'counter' not in views and (trip.actor.swimCounterUntil or 0) > trip.state.t:
            record('counter', '受け止め成功・Jで反撃')
    if 'reflect' in skill:
        if 'bubble-ready' not in views:
            status = trip.frame().storySwimCombat.reflect
            if status.ready and status.cooldown <= 0 and any(
                    not strike.reflection and strike.reflectable
                    and (strike.setAt or strike.first) <= tick < (strike.first if strike.setAt else strike.after)
                    and bubble_visible(trip, strike.x, strike.y) for strike in strikes):
                record('bubble-ready', 'K印の泡へ向き、Kで返す')
        returning = [strike.reflection for strike in strikes if strike.reflection]
        if 'bubble-return' not in views and any(
                strike.reflection and not strike.reflection.impact
                and tick > strike.reflection.at and bubble_visible(trip, strike.x, strike.y)
                for strike in strikes):
            record('bubble-return', '返した泡が敵へ向かう')
        if 'bubble-impact' not in views and any(orb.impact for orb in returning):
            record('bubble-impact', '返した泡が命中')


def build(source):
    scenes = FieldBattleScenes(WORK, pose_directory='field-packed/')
    specs = [spec for spec in read('content/field-boss-spawns.json')['fieldBosses']
             if spec['controller'] == 'waterLegend']
    rows, engine = {}, runtime()
    for spec in specs:
        arena = spec['node']
        entries = []

        def entrance(trip, guide, approach, round_index):
            checkpoint = trip.snapshot()
            restored = trip.core.restore(trip.lua.table_from(checkpoint, recursive=True), 12).story.node
            stops = [approach[0]['from'], *(leg['id'] for leg in approach)] if approach else [
                trip.state.story.node]
            warp_index = max(i for i, node in enumerate(stops)
                             if scenes.nodes[node].get('waypoint') or node == HUB)
            key = arena if round_index == 0 else arena+'-after'
            (WORK / f'{key}-ready.json').write_text(
                json.dumps(checkpoint, ensure_ascii=False)+'\n', 'utf8')
            entries.append(dict(route=[restored, *stops[warp_index:], arena],
                                entryWarp=stops[warp_index], saveKey=key))

        def combat(trip, slot, cast):
            capture_attack(scenes, spec, trip, slot, cast)

        result = replay(source, engine, spec, WORK, entrance_observer=entrance, combat_observer=combat)
        views = scenes.views[arena]
        required = {move['id'].lower()+'-warning' for move in spec['moves']}
        if 'reflect' in spec['swimPlayer']:
            required.update({'bubble-ready', 'bubble-return', 'bubble-impact'})
        if 'counter' in spec['swimPlayer']:
            required.update({'guard', 'counter'})
        if 'sonar' in spec['swimPlayer']:
            for move in spec['moves']:
                if move.get('veil'):
                    required.update(move['id'].lower()+'-'+key for key in ('hidden', 'revealed'))
        if spec.get('dashArena'):
            required.add('dash')
        if spec.get('partner'):
            assert any(key.endswith('-simultaneous') for key in views)
        assert required <= views.keys() and any(key.endswith('-recovery') for key in views), (
            arena, required - views.keys(), list(views))
        direct = next(key for key in views if
                      key.endswith(('-hidden', '-recovery')) or key in ('bubble-return', 'counter', 'dash'))
        row = dict(entries[0], directScene=direct, **result)
        if len(entries) == 2:
            row['afterEntry'] = dict(entries[1], directScene=direct, stageFilter=['bubble-ready', direct])
        rows[arena] = row
        print(arena, len(views), 'recorded scenes', flush=True)
    scenes.write()
    (WORK/'route.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2)+'\n', 'utf8')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--save', type=Path, default=ROOT/'work/fontaine-fresh-route/natlan-ready-save.json')
    build(parser.parse_args().save)
