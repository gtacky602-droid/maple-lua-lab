"""Record field boss scenes while replaying the earned Fontaine commissions."""

import json
import subprocess
import sys
from argparse import ArgumentParser
from collections import defaultdict

from build_field_boss_openings import ROOT, read, sprite_files
from runtime import native
import test_earned_fontaine_generator as generator
import test_earned_fontaine_icewind as icewind
import test_earned_fontaine_legatus as legatus
import test_earned_fontaine_tulpa as tulpa

WORK = ROOT / 'work/fontaine-field-scenes'
PROFILES = ('legacy', 'h48c32', 'h32c16')


def draw_layer(trip, mode, profile):
    frame = trip.core.frame(trip.state, mode, profile)
    assert frame.fieldBoss and frame.fieldBoss.drawCount
    return [native(frame.draws[i]) for i in range(1, frame.fieldBoss.drawCount + 1)]


def scene_parts(draws, boss, opening, node, camera, files, summon):
    sprite_indices = [i for i, draw in enumerate(draws) if draw['kind'] == 'boss_sprite']
    subjects = opening['parts']
    if boss['controller'] == 'tulpa' and summon and summon.hp > 0:
        subjects = [*subjects, dict(id='boss-' + str(summon.id), name='半人前')]
    assert len(sprite_indices) == len(subjects), (node['id'], sprite_indices)
    floor = node['platforms'][0]['y']
    parts = []
    for j, (i, subject) in enumerate(zip(sprite_indices, subjects, strict=True)):
        draw = draws[i]
        candidates = files[draw['source'], tuple(draw['box'])]
        assert len(candidates) == 1, (boss['id'], candidates)
        filename, = candidates
        packed_file = 'field-boss-packed/' + filename
        packed_art = read('assets/' + packed_file)
        assert (packed_art['source'], packed_art['box']) == (draw['source'], draw['box'])
        part = dict(id=subject['id'], name=subject['name'],
                    species='field-scene-' + filename.split('-sprites')[0],
                    file=packed_file, box=draw['box'], x=draw['x'] + camera, y=floor,
                    hover=floor - draw['y'], h=draw['h'], flip=draw['flip'],
                    anchorX=draw['anchorX'])
        stop = sprite_indices[j + 1] if j + 1 < len(sprite_indices) else len(draws)
        layers = {'marks': draws[i + 1:stop]}
        if j == 0:
            layers['behind'] = draws[:i]
        for layer, commands in layers.items():
            marks = []
            for mark in commands:
                assert mark['kind'] in ('rect', 'text')
                dx = mark['x'] - draw['x']
                marks.append(dict(mark, x=-dx-mark.get('w', 0) if draw['flip'] else dx,
                                  y=mark['y'] - draw['y']))
            if marks:
                part[layer] = marks
        parts.append(part)
    return parts


def build(source):
    WORK.mkdir(exist_ok=True, parents=True)
    files = sprite_files()
    nodes = {n['id']: n for n in read('content/story-graph.json')['nodes']}
    bosses = {b['node']: b for b in read('content/field-boss-spawns.json')['fieldBosses']}
    openings = read('content/field-boss-openings.json')
    scenes = defaultdict(dict)

    def record(trip, cast, key, label):
        node = trip.state.story.node
        views = scenes[node]
        if key in views:
            return
        previous_camera, packed = trip.state.camera, trip.state.packRectArt
        camera = round(previous_camera)
        try:
            trip.state.camera, trip.state.packRectArt = camera, False
            png = draw_layer(trip, 'sprite', 'legacy')
            parts = scene_parts(png, bosses[node], openings[node], nodes[node], camera, files, cast.summon)
            refs = {profile: draw_layer(trip, 'rect', profile) for profile in PROFILES}
        finally:
            trip.state.camera, trip.state.packRectArt = previous_camera, packed
        (WORK / f'{node}-{key}.json').write_text(
            json.dumps(dict(png=png, **refs), ensure_ascii=False, separators=(',', ':')), 'utf8')
        views[key] = dict(label=label, order=len(views), camera=camera, parts=parts,
                          move=cast.move.id, tick=cast.tick)

    def generator_scene(trip, cast):
        if cast.move.kind != 'quake':
            return
        if cast.tick == 72:
            record(trip, cast, 'gravity-field', '低重力場・三連震の予告')
        if cast.tick == 146:
            record(trip, cast, 'second-pulse', '三連震・2発目')
        if cast.tick == cast.move.recover:
            record(trip, cast, 'recovery', '重力場が消えた後の反撃')

    def tulpa_scene(trip, cast, stop):
        summon = cast.move.summon
        if not summon:
            return
        if stop and cast.tick == summon.spawn:
            record(trip, cast, 'half', '半人前が出現・合流までの残り時間')
        if cast.tick == summon.merge:
            key, label = ('blocked', '合流を阻止した後の水波') if stop else ('merged', '合流成功で広がった水波')
            record(trip, cast, key, label)

    def icewind_scene(trip, cast):
        move = cast.move
        if not move.id.endswith('03'):
            return
        if cast.tick == move.lock:
            record(trip, cast, 'finale', '終幕の予告・回避する順番')
        if cast.tick == move.recover:
            record(trip, cast, 'recovery', '二人の動きが止まる反撃時間')

    def legatus_scene(trip, cast, stop):
        rules = cast.move.resonator
        if not rules:
            return
        if stop and cast.tick == rules.spawn:
            record(trip, cast, 'resonator', '共鳴器が出現・破壊までの残り時間')
        if not stop and cast.tick == rules.release:
            record(trip, cast, 'release', '共鳴器を残したときの音波')
        if stop and cast.interrupted and cast.tick == cast.ends - rules.stagger:
            record(trip, cast, 'interrupted', '共鳴器を破壊・反撃時間')

    route = dict(generator=generator.run(source, generator_scene),
                 tulpa=tulpa.run(tulpa.SOURCE, tulpa_scene),
                 icewind=icewind.run(icewind_scene))
    subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / 'test_fontaine_navia_photo.py'),
                    '--earned', '--work-only'], cwd=ROOT, check=True)
    route['legatus'] = legatus.run(legatus_scene)
    assert sorted(len(views) for views in scenes.values()) == [2, 2, 3, 3, 3], scenes.keys()
    (ROOT / 'content/field-boss-scenes.json').write_text(
        json.dumps(scenes, ensure_ascii=False, indent=2, sort_keys=True) + '\n', 'utf8')
    (WORK / 'route.json').write_text(json.dumps(route, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print({node: list(views) for node, views in scenes.items()})


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--from-save', default=generator.SOURCE)
    build(parser.parse_args().from_save)
