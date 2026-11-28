"""Extract ordered sprite and cue layers from a live Lua field encounter."""

import json
from collections import defaultdict
from functools import lru_cache

from build_field_boss_openings import ROOT, read, sprite_files
from runtime import native

SCENE_DATA = ROOT / 'content/field-boss-scenes.json'
PROFILES = ('legacy', 'h48c32', 'h32c16')


def draw_layer(trip, mode, profile):
    frame = trip.core.frame(trip.state, mode, profile)
    assert frame.fieldBoss and frame.fieldBoss.drawCount
    return [native(frame.draws[i]) for i in range(1, frame.fieldBoss.drawCount + 1)]


@lru_cache(maxsize=64)
def pose_file(filename):
    for folder in ('field-boss-packed/', 'motion-packed/', 'placement-packed/', ''):
        path = folder + filename
        if (ROOT / 'assets' / path).is_file():
            data = read('assets/' + path)
            return path, (data['source'], data['box'])
    raise FileNotFoundError(filename)


class FieldBattleScenes:
    def __init__(self, work):
        self.work = work
        work.mkdir(exist_ok=True, parents=True)
        self.files = sprite_files()
        self.nodes = {n['id']: n for n in read('content/story-graph.json')['nodes']}
        self.openings = read('content/field-boss-openings.json')
        self.views = defaultdict(dict)

    def parts(self, draws, node, camera, summon):
        indices = [i for i, draw in enumerate(draws) if draw['kind'] == 'boss_sprite']
        assert indices, node
        subjects = self.openings[node]['parts']
        geo = node == 'geo-field-court'
        if summon:
            subjects = [*subjects, dict(id='boss-' + str(summon.id), name='半人前')]
        if node == 'maguu-field-dojo' and draws[indices[0]]['source'] == 'maguu-mask-source-v1.png':
            subjects = [dict(id='maguu-mask', name='押し出す仮面'), *subjects]
        if not geo:
            assert len(indices) == len(subjects), (node, indices)
        floor = self.nodes[node]['platforms'][0]['y']
        parts = []
        shells = 0
        for j, i in enumerate(indices):
            draw = draws[i]
            candidates = self.files[draw['source'], tuple(draw['box'])]
            assert len(candidates) == 1, (node, candidates)
            filename, = candidates
            path, crop = pose_file(filename)
            assert crop == (draw['source'], draw['box'])
            if geo and filename == 'geo-shell-sprites.json':
                shells += 1
                subject = dict(id=f'geo-shell-{shells}', name=f'外殻 {shells}')
            elif geo and filename == 'geo-pillar-sprites.json':
                subject = dict(id='geo-pillar', name='岩の柱')
            elif geo:
                assert filename == 'geo-core-sprites.json'
                subject = next(part for part in subjects if part['name'] == '元素の核')
            else:
                subject = subjects[j]
            if node == 'oceanid-field-reservoir' and j == 1:
                name = {'boar': '水猪', 'crane': '水鶴', 'frog': '水蛙'}[filename.split('-')[1]]
                subject = dict(subject, name='水の幻形・' + name)
            part = dict(id=subject['id'], name=subject['name'],
                        species='field-scene-' + filename.split('-sprites')[0],
                        file=path, box=draw['box'], x=draw['x'] + camera, y=floor,
                        hover=floor - draw['y'], h=draw['h'], flip=draw['flip'],
                        anchorX=draw['anchorX'])
            stop = indices[j + 1] if j + 1 < len(indices) else len(draws)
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

    def capture(self, trip, key, label, move, tick, *, summon=None):
        node = trip.state.story.node
        views = self.views[node]
        if key in views:
            return
        previous_camera, packed = trip.state.camera, trip.state.packRectArt
        camera = round(previous_camera)
        try:
            trip.state.camera, trip.state.packRectArt = camera, False
            png = draw_layer(trip, 'sprite', 'legacy')
            parts = self.parts(png, node, camera, summon)
            refs = {profile: draw_layer(trip, 'rect', profile) for profile in PROFILES}
        finally:
            trip.state.camera, trip.state.packRectArt = previous_camera, packed
        (self.work / f'{node}-{key}.json').write_text(
            json.dumps(dict(png=png, **refs), ensure_ascii=False, separators=(',', ':')), 'utf8')
        views[key] = dict(label=label, order=len(views), camera=camera, parts=parts, move=move, tick=tick)

    def write(self):
        data = read('content/field-boss-scenes.json')
        data.update(self.views)
        SCENE_DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n', 'utf8')
